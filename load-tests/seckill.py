import os
from pathlib import Path
from queue import Empty, Queue
from urllib.parse import urlsplit

from gevent import sleep
from locust import HttpUser, task
from locust.exception import StopUser


# 每行一个已登录测试用户的原始 authorization 令牌，避免在脚本中存放凭证。
token_file = os.getenv("REVIEW_TOKEN_FILE")
voucher_id = os.getenv("REVIEW_VOUCHER_ID")
tokens = Queue()
if token_file:
    for token in dict.fromkeys(line.strip() for line in Path(token_file).read_text(encoding="utf-8").splitlines()):
        if token:
            tokens.put(token)


class SeckillUser(HttpUser):
    host = "http://127.0.0.1:8081"

    def on_start(self):
        # 秒杀会写入订单，只允许本地开发实例，并要求指定测试券和令牌文件。
        if urlsplit(self.host).hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise StopUser("秒杀压测仅允许本地后端")
        if not voucher_id or not voucher_id.isdecimal() or int(voucher_id) < 1:
            raise StopUser("请设置有效的 REVIEW_VOUCHER_ID")
        try:
            token = tokens.get_nowait()
        except Empty:
            raise StopUser("测试用户令牌不足，请设置 REVIEW_TOKEN_FILE") from None
        self.client.headers.update({"authorization": token})

    def read_result(self, response):
        if response.status_code != 200:
            response.failure(f"HTTP {response.status_code}")
            return None
        try:
            result = response.json()
        except ValueError:
            response.failure("响应不是 JSON")
            return None
        if not isinstance(result, dict) or result.get("success") is not True:
            response.failure(f"业务拒绝: {result.get('errorMsg', '未知错误') if isinstance(result, dict) else '响应结构异常'}")
            return None
        data = result.get("data")
        if data is None:
            response.failure("业务数据缺失")
        return data

    @task
    def seckill_once(self):
        # 每个独立令牌只提交一次秒杀；受理成功后使用订单号查询最终处理状态。
        with self.client.post(f"/voucher-order/seckill/{voucher_id}",
                              name="/voucher-order/seckill/{id}", catch_response=True) as response:
            order_id = self.read_result(response)
            if order_id is not None and not isinstance(order_id, (str, int)):
                response.failure("订单号格式异常")
        if not isinstance(order_id, (str, int)):
            # 业务拒绝或传输失败已在 read_result 中记录。
            raise StopUser()
        for attempt in range(20):
            sleep(0.5)
            with self.client.get(f"/voucher-order/{order_id}", name="/voucher-order/{id}",
                                 catch_response=True) as response:
                result = self.read_result(response)
                if result is None:
                    break
                if not isinstance(result, dict):
                    response.failure("订单状态缺失")
                    break
                state = result.get("state")
                if state == "SUCCESS":
                    break
                if state == "FAILED":
                    response.failure(f"下单失败: {result.get('message', '未知原因')}")
                    break
                if state != "PENDING" or attempt == 19:
                    response.failure("订单状态异常或等待超时")
                    break
        # 保持用户结束，防止循环任务再次提交秒杀请求。
        raise StopUser()
