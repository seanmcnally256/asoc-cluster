-- CloudTrail management events, one row per event, as an OCSF API Activity
-- (class 6003). Columns are OCSF attribute paths with "." written as "_":
-- api_operation is api.operation, actor_user_uid is actor.user.uid.
-- Whatever has no OCSF home stays in `unmapped`; the original record in `raw`.
-- SQS delivers at least once: ReplacingMergeTree drops duplicate event IDs.
CREATE TABLE IF NOT EXISTS soc.cloudtrail
(
    time                    DateTime64(3, 'UTC'),
    class_uid               UInt16 DEFAULT 6003,
    category_uid            UInt8 DEFAULT 6,
    metadata_uid            String,
    metadata_product_name   LowCardinality(String) DEFAULT 'CloudTrail',
    api_service_name        LowCardinality(String),
    api_operation           LowCardinality(String),
    api_request_uid         String,
    actor_user_type         LowCardinality(String),
    actor_user_uid          String,
    actor_session_issuer    String,
    src_endpoint_ip         String,
    http_request_user_agent String,
    cloud_region            LowCardinality(String),
    cloud_account_uid       LowCardinality(String),
    status                  LowCardinality(String),
    status_code             LowCardinality(String),
    status_detail           String,
    read_only               Nullable(Bool),
    unmapped                String CODEC(ZSTD(3)),
    raw                     String CODEC(ZSTD(3)),
    ingested_at             DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYYYYMMDD(time)
ORDER BY (time, metadata_uid)
TTL toDateTime(time) + INTERVAL 30 DAY DELETE;
