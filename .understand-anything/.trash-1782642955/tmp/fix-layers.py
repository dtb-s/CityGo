import json, os, re

pr = r"E:\00_STD\CS\CityGo"

with open(os.path.join(pr, ".understand-anything/intermediate/assembled-graph.json"), "r", encoding="utf8") as f:
    graph = json.load(f)

# Normalize all filePaths to use forward slashes
for n in graph["nodes"]:
    if "filePath" in n and n["filePath"]:
        n["filePath"] = n["filePath"].replace("\\", "/")

# Rebuild path_to_id from FILE-LEVEL nodes ONLY (not function/class)
# This ensures each filePath maps to the correct file/config/document node ID
file_level_types = {'file','config','document','service','table','pipeline','schema','resource','endpoint'}
path_to_id = {}
for n in graph["nodes"]:
    fp = n.get("filePath", "")
    if fp and n["type"] in file_level_types:
        path_to_id[fp] = n["id"]

all_file_ids = [n["id"] for n in graph["nodes"] if n["type"] in file_level_types]

def fp_split(fp):
    """Split file path into directory segments"""
    return fp.replace("\\", "/").split("/")

# Build layers based on path patterns
layer_rules = [
    ("layer:entry-point", "Application Entry", "Spring Boot application entry point",
     lambda fp: fp.endswith("HmDianPingApplication.java")),
    ("layer:config", "Configuration", "Spring, MyBatis, Redis, RocketMQ, and web configuration",
     lambda fp: "config" in fp_split(fp) and fp.endswith(".java")),
    ("layer:controller", "API Layer (Controllers)", "REST controllers handling HTTP request/response",
     lambda fp: "controller" in fp_split(fp) and fp.endswith(".java")),
    ("layer:service", "Service Layer", "Business logic interfaces and implementations",
     lambda fp: "service" in fp_split(fp) and fp.endswith(".java")),
    ("layer:data-access", "Data Access (Mappers)", "MyBatis mapper interfaces for database operations",
     lambda fp: "mapper" in fp_split(fp) and fp.endswith(".java")),
    ("layer:entity", "Domain Entities", "Java entity classes mapping to database tables",
     lambda fp: "entity" in fp_split(fp) and fp.endswith(".java")),
    ("layer:dto", "DTOs", "Data transfer objects for API communication",
     lambda fp: "dto" in fp_split(fp) and fp.endswith(".java")),
    ("layer:interceptor-listener", "Middleware", "HTTP interceptors and MQ message listeners",
     lambda fp: ("interceptor" in fp_split(fp) or "listener" in fp_split(fp)) and fp.endswith(".java")),
    ("layer:utils", "Utilities", "Helper classes, Redis utilities, and common tools",
     lambda fp: "utils" in fp_split(fp) and fp.endswith(".java")),
    # (removed - all resource files are covered by more specific layers below)
    ("layer:test", "Tests", "Unit and integration test files",
     lambda fp: fp.startswith("src/test/")),
    ("layer:project-build", "Project & Build Configuration", "Build and project-level configuration files",
     lambda fp: fp in ("pom.xml", ".gitignore")),
    ("layer:docs", "Documentation", "Project documentation and API test files",
     lambda fp: fp in ("README.md", "api-test.http")),
    ("layer:tooling", "Tooling Config", "Maven wrapper and analysis config",
     lambda fp: fp.startswith(".mvn/") or fp.startswith(".understand-anything/") or fp == "mvnw"),
    ("layer:lua-scripts", "Lua Scripts", "Redis atomic operation scripts",
     lambda fp: fp.endswith(".lua")),
    ("layer:sql-schema", "SQL Schema", "Database schema table definitions",
     lambda fp: fp.endswith(".sql")),
    ("layer:mapper-xml", "MyBatis Mapper XML", "SQL mapping XML configuration",
     lambda fp: fp.endswith("VoucherMapper.xml")),
    ("layer:app-config", "Application Config", "Spring Boot application YAML configuration",
     lambda fp: fp.endswith("application.yaml")),
]

layers = []
seen_ids = set()

for lid, lname, ldesc, rule in layer_rules:
    ids = [path_to_id[fp] for fp in path_to_id if rule(fp) and fp in path_to_id]
    if ids:
        layers.append({"id": lid, "name": lname, "description": ldesc, "nodeIds": ids})
        for nid in ids:
            seen_ids.add(nid)

# Check for unassigned
all_file_id_set = set(all_file_ids)
unassigned = all_file_id_set - seen_ids
if unassigned:
    print(f"WARNING: {len(unassigned)} file nodes still unassigned:")
    for uid in sorted(unassigned):
        fp = ""
        for k, v in path_to_id.items():
            if v == uid:
                fp = k
                break
        print(f"  {uid}  ({fp})")

graph["layers"] = layers

# Tour
tour = [
    {"order": 1, "title": "项目概览",
     "description": "从 README 了解 CityGo 项目的架构设计思路和技术选型：Spring Boot + Redis + RocketMQ + Caffeine 二级缓存。",
     "nodeIds": [path_to_id.get("README.md", "")]},
    {"order": 2, "title": "应用入口",
     "description": "Spring Boot 主启动类，从这里开始跟踪请求的生命周期。",
     "nodeIds": [path_to_id.get("src/main/java/com/hmdp/HmDianPingApplication.java", "")]},
    {"order": 3, "title": "配置层",
     "description": "Spring 配置类：MVC 拦截器注册、MyBatis-Plus 分页、Redisson 分布式锁、RocketMQ 队列、全局异常处理。",
     "nodeIds": [v for k,v in path_to_id.items() if "config" in fp_split(k) and k.endswith(".java")]},
    {"order": 4, "title": "领域模型",
     "description": "实体类对应数据库表结构，使用 MyBatis-Plus @TableName/@TableField 注解映射。",
     "nodeIds": [v for k,v in path_to_id.items() if "entity" in fp_split(k) and k.endswith(".java")]},
    {"order": 5, "title": "数据传输对象",
     "description": "DTO 用于 API 请求/响应的数据封装。",
     "nodeIds": [v for k,v in path_to_id.items() if "dto" in fp_split(k) and k.endswith(".java")]},
    {"order": 6, "title": "数据访问层",
     "description": "MyBatis Mapper 接口封装数据库 CRUD 操作。",
     "nodeIds": [v for k,v in path_to_id.items() if "mapper" in fp_split(k) and k.endswith(".java")]},
    {"order": 7, "title": "服务层",
     "description": "核心业务逻辑实现：商铺缓存(ShopServiceImpl)、秒杀(VoucherOrderServiceImpl)、博客(BlogServiceImpl)等。",
     "nodeIds": [v for k,v in path_to_id.items() if ("service" in fp_split(k) and k.endswith(".java"))]},
    {"order": 8, "title": "秒杀核心",
     "description": "VoucherOrderServiceImpl：Lua 脚本保证 Redis 原子性、RocketMQ 异步落库、分布式锁防超卖。",
     "nodeIds": [v for k,v in path_to_id.items() if k.endswith("VoucherOrderServiceImpl.java")]},
    {"order": 9, "title": "消息队列",
     "description": "RocketMQ 配置(QueueConfig)和消费者(SeckillVoucherListener)处理异步订单。",
     "nodeIds": [v for k,v in path_to_id.items() if k.endswith("QueueConfig.java") or k.endswith("SeckillVoucherListener.java")]},
    {"order": 10, "title": "Redis 缓存方案",
     "description": "Caffeine 本地缓存 + Redis + 逻辑过期，解决缓存击穿。",
     "nodeIds": [v for k,v in path_to_id.items() if k.endswith("CacheClient.java") or k.endswith("RedisConstants.java") or k.endswith("RedisData.java") or k.endswith("RedisIdWorker.java")]},
    {"order": 11, "title": "拦截器",
     "description": "RefreshTokenInterceptor + LoginInterceptor 实现登录校验和 Token 自动续期。",
     "nodeIds": [v for k,v in path_to_id.items() if k.endswith("LoginInterceptor.java") or k.endswith("RefreshTokenInterceptor.java")]},
    {"order": 12, "title": "工具与锁",
     "description": "Redis 分布式锁(SimpleRedisLock)、缓存工具(CacheClient)、正则验证等。",
     "nodeIds": [v for k,v in path_to_id.items() if "utils" in fp_split(k) and k.endswith(".java")]},
]
for step in tour:
    step["nodeIds"] = [nid for nid in step["nodeIds"] if nid]

graph["tour"] = tour

# Project metadata
graph["version"] = "1.0.0"
if "project" not in graph:
    graph["project"] = {}
graph["project"].update({
    "name": "CityGo",
    "description": "A high-concurrency local lifestyle service platform with flash-sale, caching, and MQ features",
    "languages": ["Java", "Lua", "SQL", "YAML", "Markdown"],
    "frameworks": ["Spring Boot", "MyBatis-Plus", "Redis", "RocketMQ", "Caffeine"],
    "analyzedAt": "2026-06-28T18:35:00+08:00",
    "gitCommitHash": "aa0401bcc30e9042119c3031c0120c5aff9362b6"
})

with open(os.path.join(pr, ".understand-anything/intermediate/assembled-graph.json"), "w", encoding="utf8") as f:
    json.dump(graph, f, ensure_ascii=False, indent=2)

nt = {}
for n in graph["nodes"]:
    nt[n["type"]] = nt.get(n["type"], 0) + 1
et = {}
for e in graph["edges"]:
    et[e["type"]] = et.get(e["type"], 0) + 1

print(f"Nodes: {len(graph['nodes'])} ({', '.join(f'{k}={v}' for k,v in sorted(nt.items()))})")
print(f"Edges: {len(graph['edges'])} ({', '.join(f'{k}={v}' for k,v in sorted(et.items()))})")
print(f"Layers: {len(layers)}")
print(f"Tour steps: {len(tour)}")
print(f"Unassigned: {len(unassigned)}")
