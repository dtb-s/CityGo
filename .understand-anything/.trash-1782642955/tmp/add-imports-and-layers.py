import json, os, re

pr = r"E:\00_STD\CS\CityGo"

# Load the assembled graph
with open(os.path.join(pr, ".understand-anything/intermediate/assembled-graph.json"), "r", encoding="utf8") as f:
    graph = json.load(f)

# Build a map of file path -> node id
path_to_id = {}
for n in graph["nodes"]:
    fp = n.get("filePath", "")
    if fp:
        path_to_id[fp] = n["id"]

# Also map base filenames (without .java) -> node id for import resolution
base_to_path = {}
for fp in path_to_id:
    if fp.endswith(".java"):
        base = fp.replace(".java", "").replace("\\", "/")
        base_to_path[base] = fp
        # Also try just the class name
        class_name = os.path.basename(base)
        if class_name not in base_to_path:
            base_to_path[class_name] = fp

# Read Java files and extract import statements
# Map package -> directory path
# First read HmDianPingApplication.java to get the base package
base_package = "com.hmdp"

new_edges = []
pr_norm = pr.replace("\\", "/")

# For each Java file, read imports
for fp in sorted(path_to_id.keys()):
    if not fp.endswith(".java"):
        continue

    abs_path = os.path.join(pr, fp)
    if not os.path.exists(abs_path):
        continue

    try:
        with open(abs_path, "r", encoding="utf8") as f:
            content = f.read()
    except:
        continue

    # Find all import statements
    imports = re.findall(r'^import\s+(?:static\s+)?([a-zA-Z0-9_.*]+);', content, re.MULTILINE)

    for imp in imports:
        # Skip Java standard library and third-party packages
        if imp.startswith("java.") or imp.startswith("javax.") or imp.startswith("org.springframework") or \
           imp.startswith("org.apache") or imp.startswith("com.baomidou") or \
           imp.startswith("com.fasterxml") or imp.startswith("org.slf4j") or \
           imp.startswith("cn.hutool") or imp.startswith("org.mybatis") or \
           imp.startswith("org.redisson") or imp.startswith("io.netty") or \
           imp.startswith("io.lettuce") or imp.startswith("lombok") or \
           imp.startswith("org.junit") or imp.startswith("org.mockito") or \
           imp.startswith("org.assertj") or imp.startswith("com.github.benmanes"):
            continue

        # Check if this is a project-internal import
        if imp.startswith("com.hmdp"):
            # Convert import to file path
            # e.g. com.hmdp.service.IShopService -> src/main/java/com/hmdp/service/IShopService.java
            relative_pkg = imp[len("com.hmdp."):]
            java_path_candidate = f"src/main/java/com/hmdp/{relative_pkg.replace('.', '/')}.java"
            test_path_candidate = f"src/test/java/com/hmdp/{relative_pkg.replace('.', '/')}.java"

            target_path = None
            if java_path_candidate in path_to_id:
                target_path = java_path_candidate
            elif test_path_candidate in path_to_id:
                target_path = test_path_candidate

            # Try without the trailing .* (star imports like import com.hmdp.entity.*)
            if target_path is None and imp.endswith(".*"):
                base_dir = f"src/main/java/com/hmdp/{relative_pkg.replace('.', '/')[:-2]}"
                base_dir_test = f"src/test/java/com/hmdp/{relative_pkg.replace('.', '/')[:-2]}"
                for existing_fp in path_to_id:
                    if existing_fp.startswith(base_dir) or existing_fp.startswith(base_dir_test):
                        target_path = existing_fp
                        break  # Just take the first match for star imports

            if target_path and target_path in path_to_id:
                source_id = path_to_id[fp]
                target_id = path_to_id[target_path]
                if source_id != target_id:
                    edge = {
                        "source": source_id,
                        "target": target_id,
                        "type": "imports",
                        "direction": "forward",
                        "weight": 0.7
                    }
                    if edge not in new_edges:
                        new_edges.append(edge)
        elif imp.startswith("org.junit") or imp.startswith("org.mockito"):
            continue  # test framework, skip

# Add the new import edges
existing_edge_set = set()
for e in graph["edges"]:
    existing_edge_set.add((e["source"], e["target"], e["type"]))

added = 0
for e in new_edges:
    key = (e["source"], e["target"], e["type"])
    if key not in existing_edge_set:
        graph["edges"].append(e)
        existing_edge_set.add(key)
        added += 1

print(f"Added {added} new import edges (from {len(new_edges)} candidates)")

# Now add some non-code edges (config, document, table)
# README -> key files (documents)
readme_id = path_to_id.get("README.md")
if readme_id:
    for key_fp in ["HmDianPingApplication.java", "VoucherOrderServiceImpl.java", "ShopServiceImpl.java"]:
        # Find by filename ending
        for fp, nid in path_to_id.items():
            if fp.endswith(key_fp):
                edge = {"source": readme_id, "target": nid, "type": "documents", "direction": "forward", "weight": 0.5}
                key = (edge["source"], edge["target"], edge["type"])
                if key not in existing_edge_set:
                    graph["edges"].append(edge)
                    existing_edge_set.add(key)
                    print(f"  Added documents: README -> {fp}")

# application.yaml -> all config classes (configures)
for fp, nid in path_to_id.items():
    if fp.endswith("application.yaml"):
        app_yaml_id = nid
        for fp2, nid2 in path_to_id.items():
            if "config" in fp2.replace("\\", "/").split("/") and fp2.endswith(".java"):
                edge = {"source": app_yaml_id, "target": nid2, "type": "configures", "direction": "forward", "weight": 0.6}
                key = (edge["source"], edge["target"], edge["type"])
                if key not in existing_edge_set:
                    graph["edges"].append(edge)
                    existing_edge_set.add(key)

# SQL -> connected entity files (migrates)
sql_id = path_to_id.get("src/main/resources/db/hmdp.sql")
if sql_id:
    for fp, nid in path_to_id.items():
        if "entity" in fp.replace("\\", "/").split("/") and fp.endswith(".java"):
            edge = {"source": sql_id, "target": nid, "type": "migrates", "direction": "forward", "weight": 0.7}
            key = (edge["source"], edge["target"], edge["type"])
            if key not in existing_edge_set:
                graph["edges"].append(edge)
                existing_edge_set.add(key)

# Lua scripts -> Redis config
lua_files = [fp for fp in path_to_id if fp.endswith(".lua")]
redis_config = path_to_id.get("src/main/java/com/hmdp/config/RedissonConfig.java")
for lua_fp in lua_files:
    if redis_config:
        edge = {"source": lua_files[lua_fp] if isinstance(lua_files, dict) else path_to_id[lua_fp],
                "target": redis_config, "type": "depends_on", "direction": "forward", "weight": 0.6}
        key = (edge["source"], edge["target"], edge["type"])
        if key not in existing_edge_set:
            graph["edges"].append(edge)
            existing_edge_set.add(key)

# Actually fix lua file edges properly
lua_ids = {fp: nid for fp, nid in path_to_id.items() if fp.endswith(".lua")}
for lua_fp, lua_nid in lua_ids.items():
    if redis_config:
        edge = {"source": redis_config, "target": lua_nid, "type": "depends_on", "direction": "forward", "weight": 0.6}
        key = (edge["source"], edge["target"], edge["type"])
        if key not in existing_edge_set:
            graph["edges"].append(edge)
            existing_edge_set.add(key)

# --- LAYERS ---
layers = [
    {
        "id": "layer:entry-point",
        "name": "Application Entry",
        "description": "Spring Boot application entry point and global configuration",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.endswith("HmDianPingApplication.java")]
    },
    {
        "id": "layer:config",
        "name": "Configuration",
        "description": "Spring, MyBatis, Redis, RocketMQ, and web configuration",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "config" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "id": "layer:controller",
        "name": "API Layer (Controllers)",
        "description": "REST controllers handling HTTP request/response",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "controller" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "id": "layer:service",
        "name": "Service Layer",
        "description": "Business logic interfaces and implementations",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "service" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "id": "layer:data-access",
        "name": "Data Access (Mappers)",
        "description": "MyBatis mapper interfaces for database operations",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "mapper" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "id": "layer:entity",
        "name": "Domain Entities",
        "description": "Java entity classes mapping to database tables",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "entity" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "id": "layer:dto",
        "name": "DTOs",
        "description": "Data transfer objects for API communication",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "dto" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "id": "layer:interceptor",
        "name": "Middleware (Interceptors & Listeners)",
        "description": "HTTP interceptors and MQ message listeners",
        "nodeIds": [nid for fp, nid in path_to_id.items() if ("interceptor" in fp.replace("\\", "/").split("/") or "listener" in fp.replace("\\", "/").split("/")) and fp.endswith(".java")]
    },
    {
        "id": "layer:utils",
        "name": "Utilities",
        "description": "Helper classes, Redis utilities, and common tools",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "utils" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "id": "layer:resources",
        "name": "Resources & Config Files",
        "description": "Application config, SQL schema, Lua scripts, and mapping XMLs",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.startswith("src/main/resources/")]
    },
    {
        "id": "layer:test",
        "name": "Tests",
        "description": "Unit and integration test files",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.startswith("src/test/")]
    },
    {
        "id": "layer:project-config",
        "name": "Project Configuration",
        "description": "Build and project-level configuration files",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp in ("pom.xml", ".gitignore")]
    },
    {
        "id": "layer:docs",
        "name": "Documentation",
        "description": "Project documentation and API test files",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp == "README.md" or fp == "api-test.http"]
    }
]

# Validate layer nodeIds exist in the graph
all_node_ids = set(n["id"] for n in graph["nodes"])
for layer in layers:
    valid_ids = [nid for nid in layer["nodeIds"] if nid in all_node_ids]
    if len(valid_ids) < len(layer["nodeIds"]):
        dropped = len(layer["nodeIds"]) - len(valid_ids)
        print(f"  Layer '{layer['name']}': dropped {dropped} dangling references")
    layer["nodeIds"] = valid_ids

graph["layers"] = layers

# --- TOUR ---
tour = [
    {
        "order": 1,
        "title": "项目概览",
        "description": "从 README 了解 CityGo 项目的架构设计思路和技术选型。",
        "nodeIds": [path_to_id.get("README.md", "")]
    },
    {
        "order": 2,
        "title": "应用入口",
        "description": "Spring Boot 主启动类，从这里开始跟踪请求的生命周期。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.endswith("HmDianPingApplication.java")]
    },
    {
        "order": 3,
        "title": "配置层",
        "description": "Spring 配置类：MVC、MyBatis、Redisson、RocketMQ 队列和全局异常处理。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "config" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "order": 4,
        "title": "领域模型",
        "description": "实体类，对应数据库表结构，使用 MyBatis-Plus 注解映射。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "entity" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "order": 5,
        "title": "数据访问层",
        "description": "MyBatis Mapper 接口，封装数据库 CRUD 操作。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "mapper" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    },
    {
        "order": 6,
        "title": "服务层",
        "description": "核心业务逻辑实现，包括优惠券秒杀、商铺缓存、博客点赞等。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if ("service/impl" in fp.replace("\\", "/") and fp.endswith(".java"))]
    },
    {
        "order": 7,
        "title": "秒杀核心实现",
        "description": "VoucherOrderServiceImpl 是秒杀系统的核心：使用 Lua 脚本保证原子性、RocketMQ 异步落库、分布式锁防超卖。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.endswith("VoucherOrderServiceImpl.java")]
    },
    {
        "order": 8,
        "title": "消息队列",
        "description": "RocketMQ 配置和消费者，异步处理秒杀订单的库存扣减和订单生成。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.endswith("QueueConfig.java") or fp.endswith("SeckillVoucherListener.java")]
    },
    {
        "order": 9,
        "title": "Redis 缓存方案",
        "description": "二级缓存架构：Caffeine（本地缓存）+ Redis + 逻辑过期方案，解决缓存击穿问题。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.endswith("CacheClient.java") or fp.endswith("ShopServiceImpl.java") or fp.endswith("RedisConstants.java")]
    },
    {
        "order": 10,
        "title": "拦截器与限流",
        "description": "登录拦截器（双重校验 + Token 刷新）、滑动窗口限流（基于 Redis ZSet + Lua）。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if fp.endswith("LoginInterceptor.java") or fp.endswith("RefreshTokenInterceptor.java")]
    },
    {
        "order": 11,
        "title": "工具类与测试",
        "description": "Redis ID 生成器、分布式锁实现、正则工具、密码编码器等工具类。",
        "nodeIds": [nid for fp, nid in path_to_id.items() if "utils" in fp.replace("\\", "/").split("/") and fp.endswith(".java")]
    }
]

# Validate tour nodeIds
for step in tour:
    step["nodeIds"] = [nid for nid in step["nodeIds"] if nid in all_node_ids]

graph["tour"] = tour

# Update project metadata
graph["version"] = "1.0.0"
if "project" not in graph:
    graph["project"] = {}
graph["project"].update({
    "name": "CityGo",
    "description": "A high-concurrency local lifestyle service platform (similar to Dianping) with flash-sale, caching, and MQ features",
    "languages": ["Java", "Lua", "SQL", "YAML", "Markdown"],
    "frameworks": ["Spring Boot", "MyBatis-Plus", "Redis", "RocketMQ", "Caffeine"],
    "analyzedAt": "2026-06-28T18:30:00+08:00",
    "gitCommitHash": "aa0401bcc30e9042119c3031c0120c5aff9362b6"
})

# Write updated graph
with open(os.path.join(pr, ".understand-anything/intermediate/assembled-graph.json"), "w", encoding="utf8") as f:
    json.dump(graph, f, ensure_ascii=False, indent=2)

total_edges = len(graph["edges"])
total_layers = len(layers)
total_tour = len(tour)
print(f"\nFinal graph: {len(graph['nodes'])} nodes, {total_edges} edges")
print(f"Layers: {total_layers}")
print(f"Tour steps: {total_tour}")
print("Written to assembled-graph.json")
