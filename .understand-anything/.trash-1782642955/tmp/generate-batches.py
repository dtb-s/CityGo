import json, os, sys

pr = r"E:\00_STD\CS\CityGo"

# Load batches.json for import data and batch structure
with open(os.path.join(pr, ".understand-anything/intermediate/batches.json"), "r", encoding="utf8") as f:
    batch_meta = json.load(f)

# Load all extraction results
extractions = {}
for bi in range(1, 5):
    path = os.path.join(pr, f".understand-anything/tmp/ua-file-extract-results-{bi}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf8") as f:
            extractions[bi] = json.load(f)

CATEGORY_NODE_TYPES = {
    "code": "file",
    "config": "config",
    "docs": "document",
    "data": "table",
    "infra": "service",
    "script": "file",
    "markup": "file",
}

# Build file info from batches.json
file_info = {}
for b in batch_meta["batches"]:
    bi = b["batchIndex"]
    import_data = b.get("batchImportData", {})
    for f in b["files"]:
        file_info[f["path"]] = {
            "batchIndex": bi,
            "language": f["language"],
            "sizeLines": f["sizeLines"],
            "fileCategory": f["fileCategory"],
            "importData": import_data.get(f["path"], [])
        }

all_file_paths = set(file_info.keys())

# Generate nodes for each batch
for bi in range(1, 5):
    batch = extractions[bi]
    all_nodes = []
    all_edges = []
    seen_ids = set()

    for result in batch.get("results", []):
        fpath = result["path"]
        finfo = file_info.get(fpath, {})
        cat = finfo.get("fileCategory", "code")
        lang = finfo.get("language", "unknown")
        lines = finfo.get("sizeLines", 0)

        node_type = CATEGORY_NODE_TYPES.get(cat, "file")
        prefix_map = {"file":"file", "config":"config", "document":"document", "table":"table", "service":"service"}
        prefix = prefix_map.get(node_type, "file")
        node_id = f"{prefix}:{fpath}"

        fname = os.path.basename(fpath)
        dir_parts = fpath.replace("\\", "/").split("/")

        # Determine summary and tags based on path patterns
        summary = ""
        tags = []
        complexity = "simple" if lines < 50 else ("moderate" if lines < 200 else "complex")

        if cat == "code" and fpath.endswith(".java"):
            if "entity" in dir_parts:
                summary = f"Entity class, maps to DB table fields"
                tags = ["entity", "data-model"]
            elif "controller" in dir_parts:
                summary = f"REST controller handling HTTP endpoints"
                tags = ["controller", "api-handler"]
            elif "service" in dir_parts and "impl" not in dir_parts:
                summary = f"Service interface defining business logic contract"
                tags = ["service-interface", "contract"]
            elif "service" in dir_parts and "impl" in dir_parts:
                summary = f"Service implementation containing business logic"
                tags = ["service", "business-logic"]
            elif "mapper" in dir_parts:
                summary = f"MyBatis mapper interface for database access"
                tags = ["mapper", "data-access", "mybatis"]
            elif "dto" in dir_parts:
                summary = f"DTO for API request/response data transfer"
                tags = ["dto", "data-transfer"]
            elif "config" in dir_parts:
                summary = f"Spring configuration class"
                tags = ["configuration", "spring-config"]
            elif "interceptor" in dir_parts:
                summary = f"HTTP request interceptor for authentication"
                tags = ["interceptor", "middleware"]
            elif "listener" in dir_parts:
                summary = f"RocketMQ message consumer for async processing"
                tags = ["listener", "message-consumer"]
            elif "utils" in dir_parts:
                summary = f"Utility class with common helper methods"
                tags = ["utility", "helper"]
            elif fpath.endswith("HmDianPingApplication.java"):
                summary = "Spring Boot application entry point"
                tags = ["entry-point", "spring-boot", "application"]
            elif "test" in dir_parts:
                summary = f"Test class for verifying functionality"
                tags = ["test", "integration-test"]
            else:
                summary = f"Java class"
                tags = ["java", "class"]
        elif cat == "config":
            if fpath.endswith(".yaml") or fpath.endswith(".yml"):
                summary = "Spring Boot application configuration (datasource, Redis, etc.)"
                tags = ["configuration", "spring", "yaml"]
            elif fpath.endswith(".xml") and "mapper" in fpath:
                summary = "MyBatis SQL mapping XML"
                tags = ["mapper", "mybatis", "sql-mapping"]
            elif fpath.endswith("pom.xml"):
                summary = "Maven build configuration with dependencies"
                tags = ["configuration", "maven", "build"]
            else:
                summary = f"Configuration file"
                tags = ["configuration"]
        elif cat == "docs":
            summary = "Project README documenting architecture decisions"
            tags = ["documentation", "readme", "architecture"]
        elif cat == "data" and fpath.endswith(".sql"):
            summary = "Database schema with table definitions"
            tags = ["database", "schema", "sql"]
        elif cat == "code" and fpath.endswith(".lua"):
            summary = "Lua script for atomic Redis operations"
            tags = ["lua", "redis", "script"]
        elif cat == "code" and fpath.endswith(".http"):
            summary = "HTTP API test requests"
            tags = ["api-test", "http"]
        else:
            summary = fname
            tags = ["file"]

        tags.append(lang)
        if lines > 200:
            tags.append("large-file")

        file_node = {
            "id": node_id,
            "type": node_type,
            "name": fname,
            "filePath": fpath,
            "summary": summary,
            "tags": list(dict.fromkeys(tags))[:6],
            "complexity": complexity
        }

        if fpath.endswith(".lua"):
            file_node["languageNotes"] = "Executes atomically in Redis, no transaction needed"
        if fpath.endswith("VoucherOrderServiceImpl.java"):
            file_node["languageNotes"] = "Core seckill logic: Lua + MQ async + distributed lock"
        if fpath.endswith("ShopServiceImpl.java"):
            file_node["languageNotes"] = "Implements cache-through pattern with Caffeine + Redis"

        all_nodes.append(file_node)
        seen_ids.add(node_id)

        # Function and class nodes
        classes = result.get("classes", [])
        for cls in classes:
            cls_name = cls["name"]
            methods = cls.get("methods", [])
            start_line = cls.get("startLine", 0)
            end_line = cls.get("endLine", 0)
            cls_lines = end_line - start_line

            if len(methods) >= 1 or cls_lines >= 15:
                cls_id = f"class:{fpath}:{cls_name}"
                if cls_id not in seen_ids:
                    cls_node = {
                        "id": cls_id,
                        "type": "class",
                        "name": cls_name,
                        "filePath": fpath,
                        "lineRange": [start_line, end_line],
                        "summary": f"Entity class {cls_name}, models domain data",
                        "tags": ["entity", "data-model"] if "entity" in dir_parts else ["class"],
                        "complexity": "simple" if cls_lines < 30 else ("moderate" if cls_lines < 80 else "complex")
                    }
                    all_nodes.append(cls_node)
                    seen_ids.add(cls_id)
                    all_edges.append({"source": node_id, "target": cls_id, "type": "contains", "direction": "forward", "weight": 1.0})
                    all_edges.append({"source": node_id, "target": cls_id, "type": "exports", "direction": "forward", "weight": 0.8})

        functions = result.get("functions", [])
        for fn in functions:
            fn_name = fn["name"]
            start_line = fn.get("startLine", 0)
            end_line = fn.get("endLine", 0)
            fn_lines = end_line - start_line
            if fn_lines >= 8:
                fn_id = f"function:{fpath}:{fn_name}"
                if fn_id not in seen_ids:
                    fn_node = {
                        "id": fn_id,
                        "type": "function",
                        "name": fn_name,
                        "filePath": fpath,
                        "lineRange": [start_line, end_line],
                        "summary": f"Method {fn_name}, {fn_lines} lines",
                        "tags": ["method"],
                        "complexity": "simple" if fn_lines < 20 else ("moderate" if fn_lines < 60 else "complex")
                    }
                    all_nodes.append(fn_node)
                    seen_ids.add(fn_id)
                    all_edges.append({"source": node_id, "target": fn_id, "type": "contains", "direction": "forward", "weight": 1.0})

        # Import edges
        import_paths = finfo.get("importData", [])
        for imp_path in import_paths:
            if imp_path in all_file_paths:
                imp_prefix = "file"
                all_edges.append({
                    "source": node_id,
                    "target": f"{imp_prefix}:{imp_path}",
                    "type": "imports",
                    "direction": "forward",
                    "weight": 0.7
                })

    # Filter out self-referencing edges
    all_edges = [e for e in all_edges if e["source"] != e["target"]]

    out_path = os.path.join(pr, f".understand-anything/intermediate/batch-{bi}.json")
    output = {"nodes": all_nodes, "edges": all_edges}
    with open(out_path, "w", encoding="utf8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Batch {bi}: {len(all_nodes)} nodes, {len(all_edges)} edges")

print("\nAll batches generated!")
