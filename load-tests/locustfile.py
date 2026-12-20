import os

from locust import HttpUser, between


class ReviewBase(HttpUser):
    abstract = True
    # 默认使用本地后端直连端口，避免经过前端开发服务器。
    host = "http://127.0.0.1:8081"
    wait_time = between(1, 2)

    # 初始化 SQL 中存在店铺 1 和类型 1，可通过环境变量更换测试目标。
    shop_id = int(os.getenv("REVIEW_SHOP_ID", "1"))
    type_id = int(os.getenv("REVIEW_TYPE_ID", "1"))
    city = os.getenv("REVIEW_CITY", "")

    def get_api(self, path, *, name=None, params=None):
        # 统一响应可能以 HTTP 200 返回业务失败，需要同时检查 success 字段。
        with self.client.get(path, name=name, params=params, catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
                return
            try:
                result = response.json()
            except ValueError:
                response.failure("响应不是 JSON")
                return
            if not isinstance(result, dict) or result.get("success") is not True:
                response.failure("接口返回业务失败")

    def shop_detail(self):
        # 固定店铺 ID 形成热点访问，观察店铺详情缓存的表现。
        self.get_api(f"/shop/{self.shop_id}", name="/shop/{id}")

    def shops_by_type(self):
        params = {"typeId": self.type_id, "current": 1}
        if self.city:
            params["city"] = self.city
        self.get_api("/shop/of/type", params=params)

    def hot_blogs(self):
        self.get_api("/blog/hot", params={"current": 1})

    def shop_types(self):
        self.get_api("/shop-type/list")

    def vouchers(self):
        self.get_api(f"/voucher/list/{self.shop_id}", name="/voucher/list/{shopId}")


class ReviewUser(ReviewBase):
    # 权重模拟浏览为主的混合请求场景。
    tasks = {
        ReviewBase.shop_detail: 5,
        ReviewBase.shops_by_type: 3,
        ReviewBase.hot_blogs: 2,
        ReviewBase.shop_types: 1,
        ReviewBase.vouchers: 2,
    }


class HotShopUser(ReviewBase):
    # 固定请求同一家店铺，用于单独测量热点缓存表现。
    tasks = [ReviewBase.shop_detail]
