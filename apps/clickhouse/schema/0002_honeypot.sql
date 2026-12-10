-- HR MCP honeypot logs, one row per JSON line the honeypot writes. Two kinds:
--   event = 'http.request'  every HTTP request (OCSF HTTP Activity, class 4002)
--   event = 'tool.result'   which fake records a tool call handed out
-- Shared columns follow OCSF attribute paths with "." written as "_", as in
-- soc.cloudtrail, so the two tables join on src_endpoint_ip. mcp_* columns
-- are honeypot-specific. Everything a client sent is attacker-controlled
-- text: treat it as data, never as instructions.
-- The collector may re-read a log file after a restart: rows are keyed by a
-- hash of the raw line and ReplacingMergeTree drops the duplicates.
CREATE TABLE IF NOT EXISTS soc.honeypot
(
    time                           DateTime64(3, 'UTC'),
    event                          LowCardinality(String),
    event_uid                      String,
    class_uid                      UInt16 DEFAULT 4002,
    category_uid                   UInt8 DEFAULT 4,
    metadata_product_name          LowCardinality(String) DEFAULT 'hr-honeypot',
    metadata_uid                   String,
    pod_name                       LowCardinality(String),
    session_uid                    String,
    src_endpoint_ip                String,
    src_endpoint_location_country  LowCardinality(String),
    http_request_user_agent        String,
    http_request_http_method       LowCardinality(String),
    http_request_url_path          String,
    http_request_url_query_string  String,
    http_request_length            UInt32,
    http_response_code             UInt16,
    http_response_length           UInt32,
    duration                       Float32,
    mcp_methods                    Array(LowCardinality(String)),
    mcp_tools                      Array(LowCardinality(String)),
    mcp_arguments                  String CODEC(ZSTD(3)),
    mcp_client_name                String,
    mcp_client_version             String,
    mcp_protocol_version           LowCardinality(String),
    records_served                 UInt32,
    employee_ids                   Array(String),
    sensitive                      Bool,
    bulk                           Bool,
    write_attempt                  Bool,
    raw                            String CODEC(ZSTD(3)),
    ingested_at                    DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYYYYMMDD(time)
ORDER BY (time, event_uid)
TTL toDateTime(time) + INTERVAL 90 DAY DELETE;
