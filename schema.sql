-- Table: earthquakes  (26 USGS features + alert + derived columns)
DROP TABLE IF EXISTS earthquakes;
CREATE TABLE earthquakes (
    -- ===== 26 original features =====
    id              VARCHAR(64)  NOT NULL,
    `time`          DATETIME     NOT NULL,
    updated         DATETIME     NULL,
    latitude        DOUBLE       NOT NULL,
    longitude       DOUBLE       NOT NULL,
    depth_km        DOUBLE       NOT NULL,
    mag             DOUBLE       NOT NULL,
    magType         VARCHAR(16)  NULL,
    place           VARCHAR(255) NULL,
    status          VARCHAR(20)  NULL,
    tsunami         TINYINT      NOT NULL DEFAULT 0,
    sig             INT          NULL,
    net             VARCHAR(16)  NULL,
    nst             DOUBLE       NULL,
    dmin            DOUBLE       NULL,
    rms             DOUBLE       NULL,
    gap             DOUBLE       NULL,
    magError        DOUBLE       NULL,
    depthError      DOUBLE       NULL,
    magNst          DOUBLE       NULL,
    locationSource  VARCHAR(16)  NULL,
    magSource       VARCHAR(16)  NULL,
    `types`         VARCHAR(512) NULL,
    ids             VARCHAR(512) NULL,
    sources         VARCHAR(512) NULL,
    `type`          VARCHAR(32)  NULL,
    -- ===== extra source column =====
    alert           VARCHAR(10)  NULL,            -- PAGER alert: green/yellow/orange/red/none
    -- ===== derived columns =====
    `year`          SMALLINT     NOT NULL,
    `month`         TINYINT      NOT NULL,
    `day`           TINYINT      NOT NULL,
    day_of_week     VARCHAR(10)  NOT NULL,
    `hour`          TINYINT      NOT NULL,
    depth_category  VARCHAR(16)  NOT NULL,        -- Shallow <70 | Intermediate 70-300 | Deep >300
    mag_category    VARCHAR(16)  NOT NULL,        -- Light | Moderate | Strong | Major | Great
    is_strong       TINYINT      NOT NULL,        -- mag >= 6
    is_destructive  TINYINT      NOT NULL,        -- mag >= 7
    country         VARCHAR(100) NOT NULL,
    continent       VARCHAR(30)  NOT NULL,
    est_casualties_min        BIGINT NOT NULL DEFAULT 0,
    est_economic_loss_usd_min BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    INDEX idx_time (`time`),
    INDEX idx_year_month (`year`, `month`),
    INDEX idx_country (country),
    INDEX idx_continent (continent),
    INDEX idx_mag (mag),
    INDEX idx_depth (depth_km)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
