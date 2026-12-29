def document_api_errors(result, generator, request, public):
    result["components"]["schemas"]["ApiError"] = {
        "type": "object",
        "required": ["detail", "code"],
        "properties": {"detail": {"type": "string"}, "code": {"type": "string"}},
    }
    statuses = {
        "400": "Invalid request",
        "401": "Authentication required or token invalid",
        "403": "Role or ownership required",
        "404": "Resource not found",
        "413": "JSON request exceeds the maximum size",
        "415": "Send the request as application/json",
        "409": "Business rule conflict",
        "429": "Request rate exceeded",
    }
    for path, operations in result["paths"].items():
        if path.startswith("/health"):
            continue
        for method, operation in operations.items():
            responses = operation["responses"]
            codes = {"400"} if method in {"post", "put", "patch", "get"} else set()
            if operation.get("requestBody"):
                codes.update({"413", "415"})
            if operation.get("security"):
                codes.update({"401", "403"})
            if "{" in path:
                codes.add("404")
            if path.startswith("/auth/") and path not in {"/auth/me", "/auth/logout"}:
                codes.add("429")
            if path in {"/auth/login", "/auth/refresh", "/auth/logout"}:
                codes.add("401")
            if (
                path == "/auth/signup"
                or "enroll" in path
                and method == "post"
                or path == "/events/{id}"
                and method in {"put", "patch", "delete"}
            ):
                codes.add("409")
            for code in sorted(codes):
                responses.setdefault(
                    code,
                    {
                        "description": statuses[code],
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ApiError"}
                            },
                        },
                    },
                )
    return result
