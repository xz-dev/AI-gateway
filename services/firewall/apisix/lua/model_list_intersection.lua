local core = require("apisix.core")
local http = require("resty.http")
local record_json = require("cjson.safe").new()
record_json.decode_array_with_array_mt(true)
record_json.decode_invalid_numbers(false)

local ngx = ngx
local getmetatable = getmetatable
local ipairs = ipairs
local pairs = pairs
local setmetatable = setmetatable
local string_gmatch = string.gmatch
local string_lower = string.lower
local string_match = string.match
local table_concat = table.concat
local table_insert = table.insert
local table_sort = table.sort
local tonumber = tonumber
local tostring = tostring
local type = type

local _M = {}

-- basic 腿：Sub2API（组 entitlement 名单）；original 腿：apisix-models（front-catalog 直连）→ model-catalog
local BASIC_UPSTREAM_HOST = "ai-sse-keepalive-ingress-relay"
local BASIC_UPSTREAM_PORT = 8080
local ORIGINAL_UPSTREAM_HOST = "apisix-models"
local ORIGINAL_UPSTREAM_PORT = 9080
local BASIC_MAX_BYTES = 64 * 1024 * 1024
local ORIGINAL_MAX_BYTES = 64 * 1024 * 1024
local FINAL_MAX_BYTES = 64 * 1024 * 1024
local INTERSECTION_CACHE_ENTRIES = 32
local INTERSECTION_CACHE_BYTES = 8 * 1024 * 1024
local CONNECT_TIMEOUT_MS = 3000
local SEND_TIMEOUT_MS = 5000
local READ_TIMEOUT_MS = 60000
local KEEPALIVE_TIMEOUT_MS = 60000
local KEEPALIVE_POOL_SIZE = 100
local READ_CHUNK_BYTES = 64 * 1024
local ACTIVE_DICT_NAME = "model-list-intersection"
local ACTIVE_KEY = "active"
local ACTIVE_LEASE_SECONDS = 660
-- One shared key serializes every external models request across callers and workers.
local MAX_INFLIGHT = 1
-- 槽位占满时阻塞等待：后续请求通常能命中 model-catalog 的 catalog flight 缓存
-- （leader 一次构建，follower 直接取结果），等待即复用而非排队重做。
-- 等待预算需覆盖 model-catalog 的 OverallDeadline(25s) 冷启动构建上限。
local ACQUIRE_WAIT_SECONDS = 30
local ACQUIRE_RETRY_DELAY = 0.1

local ERROR_BODY =
    '{"error":{"code":"model_catalog_intersection_failed",' ..
    '"message":"Model catalog intersection failed.",' ..
    '"type":"gateway_error"}}'
local BUSY_BODY =
    '{"error":{"code":"model_catalog_busy",' ..
    '"message":"Model catalog gateway is busy.",' ..
    '"type":"gateway_error"}}'

local OMIT_REQUEST_HEADERS = {
    ["accept-encoding"] = true,
    ["cf-connecting-ip"] = true,
    ["cf-connecting-ipv6"] = true,
    ["connection"] = true,
    ["content-length"] = true,
    ["forwarded"] = true,
    ["host"] = true,
    ["if-match"] = true,
    ["if-modified-since"] = true,
    ["if-none-match"] = true,
    ["if-unmodified-since"] = true,
    ["keep-alive"] = true,
    ["proxy-authenticate"] = true,
    ["proxy-authorization"] = true,
    ["range"] = true,
    ["te"] = true,
    ["trailer"] = true,
    ["transfer-encoding"] = true,
    ["true-client-ip"] = true,
    ["upgrade"] = true,
    ["x-client-ip"] = true,
    ["x-forwarded-for"] = true,
    ["x-original-forwarded-for"] = true,
    ["x-real-ip"] = true,
}

local OMIT_RESPONSE_HEADERS = {
    ["cache-control"] = true,
    ["connection"] = true,
    ["content-encoding"] = true,
    ["content-length"] = true,
    ["date"] = true,
    ["etag"] = true,
    ["keep-alive"] = true,
    ["server"] = true,
    ["transfer-encoding"] = true,
}

local function response_header(headers, wanted)
    wanted = string_lower(wanted)
    for name, value in pairs(headers or {}) do
        if string_lower(name) == wanted then
            return value
        end
    end
end

local function copy_request_headers(host)
    local copied = {}
    for name, value in pairs(ngx.req.get_headers()) do
        if not OMIT_REQUEST_HEADERS[string_lower(name)] then
            if type(value) == "table" then
                value = table_concat(value, ", ")
            end
            copied[name] = value
        end
    end
    local client_ip = ngx.var.remote_addr
    copied.Host = host
    copied["CF-Connecting-IP"] = client_ip
    copied["X-Forwarded-For"] = client_ip
    copied["X-Real-IP"] = client_ip
    return copied
end

local function read_body(httpc, response, max_bytes)
    if not response.body_reader then
        httpc:close()
        return nil, "upstream response has no body"
    end

    local content_length_header = response_header(response.headers, "content-length")
    local content_length = content_length_header and tonumber(content_length_header)
    if content_length and content_length > max_bytes then
        httpc:close()
        return nil, "response body exceeds limit"
    end

    local chunks = {}
    local total = 0
    while true do
        local chunk, err = response.body_reader(READ_CHUNK_BYTES)
        if err then
            httpc:close()
            return nil, "failed reading response body: " .. tostring(err)
        end
        if not chunk then
            break
        end

        total = total + #chunk
        if total > max_bytes then
            httpc:close()
            return nil, "response body exceeds limit"
        end
        table_insert(chunks, chunk)
    end

    httpc:set_keepalive(KEEPALIVE_TIMEOUT_MS, KEEPALIVE_POOL_SIZE)
    return table_concat(chunks)
end

local function fetch(host, port, path, query, max_bytes, headers)
    local httpc = http.new()
    httpc:set_timeouts(CONNECT_TIMEOUT_MS, SEND_TIMEOUT_MS, READ_TIMEOUT_MS)

    local ok, err = httpc:connect(host, port)
    if not ok then
        return nil, "failed connecting to upstream: " .. tostring(err)
    end

    local response, request_err = httpc:request({
        method = "GET",
        path = path,
        query = query,
        headers = headers,
    })
    if not response then
        httpc:close()
        return nil, "failed requesting upstream: " .. tostring(request_err)
    end
    if response.status == 401 and host == BASIC_UPSTREAM_HOST and port == BASIC_UPSTREAM_PORT then
        -- 鉴权拒绝不透传正文；即使没有 Content-Length，也不能把断开误报为 502。
        httpc:close()
        return { status = 401, headers = {}, body = "" }
    end
    if response.status == 304 then
        httpc:set_keepalive(KEEPALIVE_TIMEOUT_MS, KEEPALIVE_POOL_SIZE)
        return { status = 304, headers = response.headers, body = "" }
    end

    local body, body_err = read_body(httpc, response, max_bytes)
    if not body then
        return nil, body_err
    end

    return {
        status = response.status,
        headers = response.headers,
        body = body,
    }
end

local function catalog(document)
    if type(document) ~= "table" then
        return nil, "catalog is not an object"
    end

    local has_data = document.data ~= nil
    local has_models = document.models ~= nil
    if has_data == has_models then
        return nil, "catalog must contain exactly one model collection"
    end

    local key = has_data and "data" or "models"
    local items = document[key]
    if type(items) ~= "table" or
       (getmetatable(items) ~= core.json.array_mt and
        getmetatable(items) ~= record_json.array_mt) then
        return nil, "catalog model collection is not an array"
    end
    return {
        key = key,
        id_field = has_data and "id" or "slug",
        items = items,
    }
end

local function model_id(item, id_field)
    if type(item) ~= "table" then
        return nil, "model entry is not an object"
    end

    local id = item[id_field]
    if type(id) ~= "string" or id == "" then
        return nil, "model entry has no valid " .. id_field
    end

    local alternate_field = id_field == "id" and "slug" or "id"
    local alternate = item[alternate_field]
    if alternate ~= nil and
       (type(alternate) ~= "string" or alternate == "" or alternate ~= id) then
        return nil, "model entry has conflicting " .. alternate_field
    end
    return id
end

-- 输入已由 JSON decoder 验证；这里只定位原文边界，不把元数据数字转回 Lua 数值。
local function skip_space(body, pos)
    return body:find("%S", pos) or (#body + 1)
end

local function string_end(body, pos)
    while true do
        pos = assert(body:find('[\\"]', pos + 1))
        if body:sub(pos, pos) == '"' then
            return pos + 1
        end
        pos = pos + 1 -- 跳过转义字符；语法已经验证。
    end
end

local function value_end(body, pos)
    local first = body:sub(pos, pos)
    if first == '"' then
        return string_end(body, pos)
    end
    if first ~= "{" and first ~= "[" then
        return body:find("[,%]%}%s]", pos) or (#body + 1)
    end
    local depth = 1
    pos = pos + 1
    while depth > 0 do
        pos = assert(body:find('[%[%]{}"]', pos))
        local token = body:sub(pos, pos)
        if token == '"' then
            pos = string_end(body, pos)
        else
            depth = depth + ((token == "{" or token == "[") and 1 or -1)
            pos = pos + 1
        end
    end
    return pos
end

local function object_fields(body, start)
    local pos = skip_space(body, start + 1)
    return function()
        if body:sub(pos, pos) == "}" then
            return
        end
        local finish = string_end(body, pos)
        local key = record_json.decode(body:sub(pos, finish - 1))
        local first = skip_space(body, skip_space(body, finish) + 1)
        local last = value_end(body, first)
        pos = skip_space(body, last)
        if body:sub(pos, pos) == "," then
            pos = skip_space(body, pos + 1)
        end
        return key, first, last
    end
end

local function catalog_records(document, raw, ids_only)
    local source, err = catalog(document)
    if not source then
        return nil, err
    end
    local first, last
    for key, start, finish in object_fields(raw, skip_space(raw, 1)) do
        if key == source.key then
            if first then
                return nil, "duplicate model collection"
            end
            first, last = start, finish
        end
    end
    if not first then
        return nil, "model collection boundary missing"
    end

    local records = {}
    local pos = skip_space(raw, first + 1)
    for _, item in ipairs(source.items) do
        local id, id_err = model_id(item, source.id_field)
        if not id then
            return nil, id_err
        end
        local finish = value_end(raw, pos)
        local seen = {}
        for key in object_fields(raw, pos) do
            if key == "id" or key == "slug" then
                if seen[key] then
                    return nil, "duplicate model identity"
                end
                seen[key] = true
            end
        end
        if ids_only then
            records[id] = true
        else
            table_insert(records, {id = id, fragment = raw:sub(pos, finish - 1),
                bare = not id:find("/", 1, true), index = #records + 1})
        end
        pos = skip_space(raw, finish)
        if raw:sub(pos, pos) == "," then
            pos = skip_space(raw, pos + 1)
        end
    end
    return records, first, last
end

local function rewrite_catalog(document, raw, allowed)
    local records, first, last = catalog_records(document, raw)
    if not records then
        return nil, first
    end
    if not allowed then
        table_sort(records, function(a, b)
            if a.bare ~= b.bare then
                return a.bare
            end
            if a.id ~= b.id then
                -- LuaJIT 按 UTF-8 字节比较；有效 UTF-8 的字节序等于 Unicode 码点序。
                return a.id < b.id
            end
            return a.index < b.index
        end)
    end
    local fragments = {}
    for _, record in ipairs(records) do
        if not allowed or allowed[record.id] then
            table_insert(fragments, record.fragment)
        end
    end
    return raw:sub(1, first) .. table_concat(fragments, ",") .. raw:sub(last - 1)
end

local function apply_upstream_headers(headers)
    for name, value in pairs(headers or {}) do
        if not OMIT_RESPONSE_HEADERS[string_lower(name)] then
            ngx.header[name] = value
        end
    end
end

local function basic_passthrough(response)
    -- 提前固定 opaque 404，避免 header_filter 改写后 ngx.exit(401) 再次设置状态。
    if response.status == 401 then
        return 404, ""
    end
    apply_upstream_headers(response.headers)
    return response.status, response.body
end

local function gateway_error(reason)
    core.log.error("model-list intersection failed: ", tostring(reason or "unknown error"))
    ngx.header["Content-Type"] = "application/json"
    ngx.header["Cache-Control"] = "no-store"
    return 502, ERROR_BODY
end

local function busy_response(reason)
    core.log.warn("model-list intersection rejected: ", tostring(reason or "busy"))
    ngx.header["Content-Type"] = "application/json"
    ngx.header["Cache-Control"] = "no-store"
    ngx.header["Retry-After"] = "1"
    return 503, BUSY_BODY
end

local function acquire(ctx)
    local dict = ngx.shared[ACTIVE_DICT_NAME]
    if not dict then
        return nil, "shared admission dictionary is unavailable"
    end

    local deadline = ngx.now() + ACQUIRE_WAIT_SECONDS
    while true do
        local active, err = dict:incr(ACTIVE_KEY, 1, 0)
        if not active then
            return nil, "failed acquiring admission slot: " .. tostring(err)
        end
        if active <= MAX_INFLIGHT then
            break
        end
        dict:incr(ACTIVE_KEY, -1)
        if ngx.now() >= deadline then
            return nil, "concurrency limit reached"
        end
        ngx.sleep(ACQUIRE_RETRY_DELAY)
    end

    dict:expire(ACTIVE_KEY, ACTIVE_LEASE_SECONDS)
    ctx.model_list_intersection_acquired = true
    return true
end

function _M.release(_, ctx)
    if not ctx or not ctx.model_list_intersection_acquired then
        return
    end
    ctx.model_list_intersection_acquired = nil

    local dict = ngx.shared[ACTIVE_DICT_NAME]
    if not dict then
        return
    end

    local active = dict:incr(ACTIVE_KEY, -1)
    if active and active < 0 then
        dict:set(ACTIVE_KEY, 0, ACTIVE_LEASE_SECONDS)
    end
end

local function etag_matches(header, etag, weak)
    if not header then
        return false
    end

    local expected = weak and string_match(etag, "^[Ww]/(.*)$") or etag
    expected = expected or etag
    for value in string_gmatch(header, "[^,]+") do
        value = string_match(value, "^%s*(.-)%s*$")
        if value == "*" then
            return true
        end
        if weak then
            value = string_match(value, "^[Ww]/(.*)$") or value
        end
        if value == expected and (weak or not string_match(value, "^[Ww]/")) then
            return true
        end
    end
    return false
end

local function merge_vary(value, negotiate)
    local values = type(value) == "table" and value or {value}
    local merged = {}
    local seen = {}

    for _, entry in ipairs(values) do
        if entry then
            for token in string_gmatch(entry, "[^,]+") do
                token = string_match(token, "^%s*(.-)%s*$")
                if token == "*" then
                    return "*"
                end
                local normalized = string_lower(token)
                if token ~= "" and not seen[normalized] then
                    seen[normalized] = true
                    table_insert(merged, token)
                end
            end
        end
    end

    if not seen.authorization then
        table_insert(merged, "Authorization")
    end
    if negotiate and not seen["accept-encoding"] then
        table_insert(merged, "Accept-Encoding")
    end
    return table_concat(merged, ", ")
end

-- 只在版本目录上使用镜像自带的编码器，不覆盖 APISIX 的全局插件列表。
local has_brotli, brotli = pcall(require, "brotli")
local function catalog_encoding(header, size)
    local q = { br = 0, gzip = 0, identity = 0 }
    for token in string_gmatch(string_lower(header or ""), "[^,]+") do
        local name, params = string_match(token, "^%s*([%a]+)%s*(.-)%s*$")
        if q[name] then
            local weight = params == "" and 1 or tonumber(string_match(params, "^;%s*q%s*=%s*([%d.]+)$") or "")
            q[name] = weight and weight <= 1 and weight or 0
        end
    end
    -- 限制同步压缩的内存和单 worker 占用，超限沿用 gzip 或原文。
    if has_brotli and size <= 8 * 1024 * 1024 and q.br > 0 and q.br >= q.gzip and q.br >= q.identity then
        return "br"
    end
    if q.gzip > 0 then
        if q.gzip >= q.identity then return "gzip" end
        ngx.req.clear_header("Accept-Encoding") -- 不让下游 gzip 过滤器覆盖首选的 identity。
    end
end

local function compress_catalog(body)
    return brotli.compressor:new({ quality = 6, lgwin = 22 }):compress_full(body)
end

local function identity_etag(body)
    return '"apisix-' .. ngx.md5(body) .. '"'
end

local function final_response(response, body, etag)
    local negotiate = etag ~= nil
    etag = etag or identity_etag(body)
    local encoding = negotiate and catalog_encoding(ngx.var.http_accept_encoding, #body)
    if encoding then
        etag = "W/" .. etag
    end
    apply_upstream_headers(response.headers)
    ngx.header["Content-Type"] =
        response_header(response.headers, "content-type") or "application/json"
    ngx.header["Cache-Control"] = "private, no-cache"
    ngx.header["ETag"] = etag
    ngx.header["Vary"] = merge_vary(response_header(response.headers, "vary"), negotiate)

    if ngx.var.http_if_match and
       not etag_matches(ngx.var.http_if_match, etag, false) then
        return 412, ""
    end
    if etag_matches(ngx.var.http_if_none_match, etag, true) then
        return 304, ""
    end

    if encoding == "br" then
        local ok, encoded = pcall(compress_catalog, body)
        if ok then
            ngx.header["Content-Encoding"] = "br"
            return response.status, encoded
        end
        core.log.warn("catalog Brotli encoding failed; using HTTP fallback")
    end
    return response.status, body
end

function _M.admit(_, ctx)
    local path = ngx.var.uri
    if ngx.req.get_method() ~= "GET" or
       (path ~= "/v1/models" and path ~= "/models") then
        return
    end

    local acquired, acquire_err = acquire(ctx)
    if not acquired then
        return busy_response(acquire_err)
    end
end

function _M.list(_, ctx, negotiate)
    local status, body, headers = _M.admit(_, ctx)
    if status then
        return status, body, headers
    end

    local basic, basic_err = fetch(BASIC_UPSTREAM_HOST, BASIC_UPSTREAM_PORT,
        ngx.var.uri, ngx.var.args, BASIC_MAX_BYTES, copy_request_headers(BASIC_UPSTREAM_HOST))
    if not basic then
        return gateway_error(basic_err)
    end
    if basic.status >= 200 and basic.status < 300 then
        local document, decode_err = record_json.decode(basic.body)
        local ordered, order_err
        if document then
            ordered, order_err = rewrite_catalog(document, basic.body)
        end
        if ordered then
            return final_response(basic, ordered, negotiate and identity_etag(ordered) or nil)
        end
        core.log.warn("model-list ordering skipped: ", tostring(decode_err or order_err))
    end
    return basic_passthrough(basic)
end

local function intersection_cache()
    local cache = rawget(_G, "model_list_intersection_cache")
    if type(cache) ~= "table" then
        cache = { map = {}, order = {}, bytes = 0 }
        rawset(_G, "model_list_intersection_cache", cache)
    end
    return cache
end

local function intersection_key(path, query, allowed)
    -- 不保留其它查询参数。模型 ID 可包含 NUL，按字节长度编码，不能用分隔符拼接。
    if not string_match(query, "^client_version=[%w%._%+%-]+$") then
        return nil
    end
    local ids = {}
    local bytes = #path + #query + 2
    for id in pairs(allowed) do
        local prefix = #id .. ":"
        bytes = bytes + #prefix + #id
        if bytes > INTERSECTION_CACHE_BYTES then
            return nil
        end
        ids[#ids + 1] = prefix .. id
    end
    table_sort(ids)
    return path .. "\0" .. query .. "\0" .. table_concat(ids)
end

local function cache_put(key, entry)
    entry.bytes = #key + #entry.source_etag + #entry.etag + #entry.body
    if entry.bytes > INTERSECTION_CACHE_BYTES then
        return
    end
    local cache = intersection_cache()
    local previous = cache.map[key]
    if previous then
        cache.bytes = cache.bytes - previous.bytes
    else
        cache.order[#cache.order + 1] = key
    end
    cache.map[key] = entry
    cache.bytes = cache.bytes + entry.bytes
    while #cache.order > INTERSECTION_CACHE_ENTRIES or cache.bytes > INTERSECTION_CACHE_BYTES do
        local oldest = table.remove(cache.order, 1)
        local evicted = oldest and cache.map[oldest]
        if evicted then
            cache.bytes = cache.bytes - evicted.bytes
            cache.map[oldest] = nil
        else
            break
        end
    end
end

function _M.run(_, ctx)
    local status, body, headers = _M.admit(_, ctx)
    if status then
        return status, body, headers
    end

    local path = ngx.var.uri
    local raw_query = ngx.var.args
    if not raw_query or raw_query == "" then
        return
    end

    -- 串行双腿：basic 先行（隐式鉴权 + entitlement）；非 2xx 不发 original 腿，401 预先塑形为 opaque 404
    -- basic 腿携带与 original 相同的 query：Sub2API 带 client_version 走本地生成（mapping 并集 ∩ 组清单），
    -- slug 集合即组 entitlement；其元数据不可信（硬编码兑底），交集时仅取 slug、内容取自 model-catalog
    local basic, basic_err = fetch(BASIC_UPSTREAM_HOST, BASIC_UPSTREAM_PORT,
        path, raw_query, BASIC_MAX_BYTES, copy_request_headers(BASIC_UPSTREAM_HOST))
    if not basic then
        return gateway_error(basic_err)
    end
    if basic.status == 304 or (basic.status >= 200 and basic.status < 300 and basic.status ~= 200) then
        return gateway_error("incomplete basic catalog")
    end
    if basic.status ~= 200 then
        return basic_passthrough(basic)
    end

    local basic_document, basic_decode_err = record_json.decode(basic.body)
    if not basic_document then
        return gateway_error("invalid basic catalog: " .. tostring(basic_decode_err))
    end
    local allowed, allowed_err = catalog_records(basic_document, basic.body, true)
    if not allowed then
        return gateway_error("invalid basic catalog: " .. tostring(allowed_err))
    end
    local cache_key = intersection_key(path, raw_query, allowed)
    local cached = cache_key and intersection_cache().map[cache_key]
    local original_headers = copy_request_headers(ORIGINAL_UPSTREAM_HOST)
    if cached then
        original_headers["If-None-Match"] = cached.source_etag
    end
    local original, original_err = fetch(ORIGINAL_UPSTREAM_HOST, ORIGINAL_UPSTREAM_PORT,
        path, raw_query, ORIGINAL_MAX_BYTES, original_headers)
    if not original then
        return gateway_error(original_err)
    end
    local source_etag = response_header(original.headers, "etag")
    if original.status == 304 then
        if not cached or source_etag ~= cached.source_etag then
            return gateway_error("source validator missed")
        end
        original.status = 200
        return final_response(original, cached.body, cached.etag)
    end
    if original.status ~= 200 then
        if original.status >= 200 and original.status < 300 then
            return gateway_error("incomplete original catalog")
        end
        apply_upstream_headers(original.headers)
        return original.status, original.body
    end

    local original_document, original_decode_err = record_json.decode(original.body)
    if not original_document then
        return gateway_error("invalid original catalog: " .. tostring(original_decode_err))
    end

    local body, filter_err = rewrite_catalog(original_document, original.body, allowed)
    if not body then
        return gateway_error("invalid original catalog: " .. tostring(filter_err))
    end
    if #body > FINAL_MAX_BYTES then
        return gateway_error("filtered catalog exceeds limit")
    end
    local etag = identity_etag(body)
    if cache_key and type(source_etag) == "string" and string_match(source_etag, '^"[^"%c]+"$') then
        cache_put(cache_key, { body = body, source_etag = source_etag, etag = etag })
    end

    return final_response(original, body, etag)
end

return _M
