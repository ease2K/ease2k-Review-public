# ease2k-Review

**English** | [简体中文](README.zh-CN.md)

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

Explore nearby shops by city, publish reviews, join discussions and claim limited vouchers. The project pairs a React and TypeScript frontend with Java 21, Spring Boot, MySQL and Redis.

> [!NOTE]
> Routine maintenance of this standalone edition has ended. Development continues in [ease2k-Life](https://github.com/ease2K/ease2k-Life-public), which adds delivery, shared accounts and multi-store management.

[Local development](#local-development) · [API specification](backend/api/ease2k-review.openapi.yaml) · [Flash sales](#flash-sales-and-distributed-locks)

## Local development

Use JDK 21, Maven 3.9, Node.js 22.12+ and npm. In IntelliJ IDEA, open `backend/pom.xml` and select JDK 21 for both the project and Maven.

1. Create an **empty** `ease2k_review` database with `utf8mb4`. Import `backend/ease2k_review.sql` only after confirming the database is empty. The script drops and recreates tables.
2. Configure `MYSQL_USER` (default `root`), `MYSQL_PASSWORD`, `REDIS_PASSWORD`, mail settings and the email key below. MySQL and Redis default to `127.0.0.1` on ports 3306 and 6379.
3. Run `mvn -f backend/pom.xml spring-boot:run` from the root or launch `com.ease2k.review.Ease2kReviewApplication` on port 8081.
4. Start the [React frontend](frontend/) in another terminal.

```sh
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open the Vite URL, normally on port 5173. Vite proxies requests to 8081. Run `npm --prefix frontend run check` for type checking.

## Email authentication

Set `MAIL_USERNAME`, `MAIL_PASSWORD` and `MAIL_FROM` before startup.

- Request a code with `POST /user/code?email=...`, then send `email` and `code` to `POST /user/login`. The first successful verification creates the account.
- Accounts with a password can send `email` and `password` to the same login endpoint.
- To set or reset a password, submit the registered `email`, `code` and new `password` to `POST /user/password`. Use at least eight characters and at most 72 UTF-8 bytes, including A–Z, a–z, a digit and Unicode punctuation or a symbol. Spaces do not count as symbols. Existing passwords remain valid. Only BCrypt hashes are stored. Setting a password leaves login and session state unchanged.

Login and password changes share six-digit, single-use codes valid for five minutes. Requests are limited to one per email per minute. Each authenticated request renews the 24-hour session.

### Email digest key

Run `openssl rand -base64 32` once per environment. Store the complete output including padding in a secret manager and set `EMAIL_HMAC_SECRET` in your shell or IDE. Reuse the same 32-byte Base64-encoded key across instances and restarts. Keep it out of Git.

Redis keys beginning with `login:email:code:` and `login:email:limit:` use a hexadecimal HMAC-SHA256 digest of the trimmed, lowercase email. A key change resets the cooldown and requires fresh codes. Old keys expire within five minutes.

Use the initialization SQL for new databases. For older databases, apply the [email migration](backend/sql/email-login-migration.sql) if the email column is missing, or the [password migration](backend/sql/email-password-migration.sql) if only the password column is absent. Existing accounts have no default password.

## Single-store ordering

Bind one shop through configuration without a schema migration. Its detail page shows ordering when open, a disabled button when closed and a retry prompt on errors. Guests sign in to Review before entering Takeout. Ordinary login stays in Review. Takeout manages opening status and uses a separate guest or WeChat session, cart and order history.

| Setting | Local | Production |
| --- | --- | --- |
| `TAKEOUT_SHOP_ID` | `25` | `0` disables ordering |
| `TAKEOUT_H5_URL` | `http://127.0.0.1:5174/` | Empty by default |
| `TAKEOUT_STATUS_URL` | `http://127.0.0.1:8080/user/shop/status` | `/user/shop/status` at the customer app origin |

Run Takeout on 8080 and `npm run dev:h5` in `ease2k-customer-app` on 5174. Use Vite for [the sample restaurant](http://127.0.0.1:5173/shops/25) because the sample Nginx server also uses 8080.

In production, set `SPRING_PROFILES_ACTIVE=prod`, the same shop ID and an HTTPS customer URL on every instance. Omit login parameters, queries and fragments. Set an absolute HTTPS status URL for separate origins. Restart Review after changes. Service status is independent of cached shop details.

`GET /shop/{id}` returns an empty `services` array when disabled. Enabled pages refresh `GET /shop/{id}/takeout/status` every 15 seconds and on return. Connection and request timeouts are one and two seconds. Authenticated `POST /shop/{id}/takeout` rechecks availability and returns the fixed URL in `data` without creating an order.

## Nearby shops

Allow location access and sort by distance to filter within 1, 3, 5 or 10 km. Coordinates stay in browser memory. Wuhan and Tianjin each have 12 demo shops. Wuhan also has a test restaurant. Sample prices, images, ratings and locations are illustrative.

Try `GET /shop/of/type?typeId=0&city=武汉&x=114.292510&y=30.582340&radius=5000&current=1`. The response gives straight-line `distance` in meters.

Use Redis with GEOSEARCH. The first query loads coordinates in batches of 500 and switches to the completed index for 12 hours. Shop writes update the index. After direct SQL imports, start with `--review.geo.rebuild=true`. MySQL uses spherical distance if Redis is unavailable.

## Daily unique visitors

The site footer and shop pages estimate distinct browsers per Beijing calendar day. A random UUID in `localStorage` under `review.visitor` survives refreshes and sign-ins. With storage disabled, deduplication lasts only for the page lifetime. Shared browsers can undercount, while new devices or cleared storage can overcount. Failed requests hide the figure without blocking rendering.

- `POST /uv` and `POST /uv/shop/{id}` require a UUID in `X-Visitor-Id` and return independent updated estimates. The corresponding anonymous `GET` routes only read totals. Unknown shops return a business error.
- Lua runs PFADD, sets a 48-hour expiry on first use and runs PFCOUNT on `review:uv:site:yyyy-MM-dd` or `review:uv:shop:{id}:yyyy-MM-dd`. HyperLogLog cannot recover a visitor list. Treat these figures as trends because clients control IDs and Redis data can be lost.

## Daily check-ins

Authenticated `POST /user/sign` is idempotent for each Beijing calendar day. `GET /user/sign/count` returns zero until today’s check-in, then includes consecutive prior days. Both infer the user from the token.

Monthly Redis bitmaps use `sign:{userId}:yyyy-MM` with day one at offset zero. On December 5, `10111` gives a three-day streak. With `11111` the scan continues into November. Bitmaps have no expiry or MySQL backup, so eviction loses records.

On an isolated test Redis instance, use an empty key to simulate days 1, 3, 4 and 5. The final commands return 23 and 4.

```redis
SETBIT demo:sign:42:2026-12 0 1
SETBIT demo:sign:42:2026-12 2 1
SETBIT demo:sign:42:2026-12 3 1
SETBIT demo:sign:42:2026-12 4 1
BITFIELD demo:sign:42:2026-12 GET u5 0
BITCOUNT demo:sign:42:2026-12
```

## Flash sales and distributed locks

Lua checks the event window, stock and prior purchases before reserving inventory. Redis Stream consumers persist orders asynchronously in batches of up to 50, blocking for up to one second when idle. Both instances share MySQL and Redis. Redisson reuses the standalone Redis configuration.

Consumers call `tryLock()` on `review:lock:seckill:<userId>:<voucherId>`. Different vouchers can proceed concurrently. The watchdog renews the lock until the transaction commits and the result is updated. Contended messages remain pending and can be reclaimed after ten idle seconds. A database unique constraint and conditional stock update guard against duplicates and overselling.

The application uses `RLock`. [RedissonLockTest](backend/src/test/java/com/ease2k/review/service/impl/RedissonLockTest.java) checks partial failure rollback and successful release with `MultiLock`. Use three isolated local test instances without authentication and adjust the ports.

```sh
mvn -f backend/pom.xml -Dtest=RedissonLockTest -Dcache.test.port=16482 -Dlock.second.port=16483 -Dlock.third.port=16484 test
```

## Serve the build with Nginx

Install Nginx separately. After installing frontend dependencies, run the following from the root. The build checks TypeScript and writes `frontend/dist`. The supplied configuration falls back to the React entry page for nested routes.

```sh
npm --prefix frontend run build
nginx -t -p "$PWD/backend/src/main/resources/nginx-1.18.0/" -c conf/nginx.conf
```

Nginx distributes `/api` requests evenly between 8081 and 8082. Keep 8081 running and start the second instance with the same MySQL, Redis, email key and image directory.

```sh
mvn -f backend/pom.xml spring-boot:run -Dspring-boot.run.arguments=--server.port=8082
```

Workers scale with CPU count and share upstream state. Each allows 4,096 connections including clients and upstreams. Set `SPRING_PROFILES_ACTIVE=prod` on both instances for INFO logging instead of local DEBUG. If 8082 refuses connections, Nginx retries 8081 and pauses 8082 for ten seconds. Remove 8082 from the upstream for sustained single-instance use.

After validation, start Nginx or append `-s reload` to reload an existing process.

```sh
nginx -p "$PWD/backend/src/main/resources/nginx-1.18.0/" -c conf/nginx.conf
```

Open [the site](http://localhost:8080/). Images default to `backend/src/main/resources/nginx-1.18.0/html/imgs`. If you set `IMAGE_UPLOAD_DIR`, update both Nginx’s `/imgs/` mapping and [Vite configuration](frontend/vite.config.ts).

## Comments and replies

Guests can read discussions. Signed-in users can post, reply, like and delete their own comments. Replies appear newest first in pages of ten.

- `GET /blog-comments/of/{blogId}?current=1&sort=latest&parent=0` returns `items`, `hasMore` and the visible thread `total`. Use a root ID for replies or `sort=hot` to rank by likes, then time and ID descending.
- `POST /blog-comments/{blogId}` accepts `{"content":"Do I need a reservation?"}` and optional `answerId` for the direct reply target. The server infers the author and thread. Limit content to 255 UTF-16 code units.
- `PUT /blog-comments/{blogId}/item/{id}/like?liked=true` sets the desired state. Use false to undo. Redis tracks members in `review:comment:liked:{id}`. MySQL stores the cardinality for ranking. Repeating the desired state can resynchronize separate writes. A count cannot reconstruct missing members.
- `DELETE /blog-comments/{blogId}/item/{id}` marks the author’s comment as status 3. A deleted root with visible replies leaves an anonymous placeholder excluded from totals. Statuses 1 and 2 hide the thread.

Inserts and deletes lock the post and update visible counts in one transaction. The seed includes 24 posts and 96 comments and replies across both cities. The test restaurant starts without posts.

## Posts and likes

Publishing opens the detail page. Guests can read `GET /blog/{id}` and see the earliest five remaining likes at `GET /blog/likes/{id}`. Author pages filter popular posts.

Authenticated `PUT /blog/like/{id}?liked=true` sets a like, false removes it and omission toggles it. The client sends the target state for idempotence. MySQL keeps historical totals while Redis stores users and timestamps in `blog:liked:{postId}`. Historical totals cannot reconstruct rankings. Independent writes or Redis loss may leave counts and membership inconsistent.

## License

Original software and technical documentation that ease2k has the right to license are covered by [MITNC-1.0](LICENSE) (MIT + NO CLAUDE License). Third-party code, dependencies, course templates, contributions and assets retain their respective licenses. Personal writing, journal entries, images, certificates and other reserved content are excluded.
