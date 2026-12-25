-- Enterprise Manufacturing Intelligence & Data Quality Analytics Platform
-- PostgreSQL 15+ Normalized Relational Schema

DROP TABLE IF EXISTS quality_inspections CASCADE;
DROP TABLE IF EXISTS production CASCADE;
DROP TABLE IF EXISTS machine_performance CASCADE;
DROP TABLE IF EXISTS suppliers CASCADE;
DROP TABLE IF EXISTS factories CASCADE;

CREATE TABLE factories (
    factory_id          VARCHAR(16) PRIMARY KEY,
    factory_name        VARCHAR(120) NOT NULL,
    country             VARCHAR(80)  NOT NULL,
    region              VARCHAR(60)  NOT NULL,
    production_capacity INTEGER      NOT NULL CHECK (production_capacity > 0)
);

CREATE TABLE production (
    production_id       VARCHAR(24) PRIMARY KEY,
    factory_id          VARCHAR(16) NOT NULL REFERENCES factories (factory_id) ON UPDATE CASCADE,
    production_line     VARCHAR(16) NOT NULL,
    product_id          VARCHAR(24) NOT NULL,
    production_date     DATE        NOT NULL,
    shift               VARCHAR(16) NOT NULL CHECK (shift IN ('Morning', 'Afternoon', 'Night')),
    units_produced      INTEGER     NOT NULL CHECK (units_produced > 0),
    units_passed        INTEGER     NOT NULL CHECK (units_passed >= 0 AND units_passed <= units_produced),
    units_failed        INTEGER     NOT NULL CHECK (units_failed >= 0 AND units_passed + units_failed = units_produced),
    production_duration NUMERIC(6, 2) NOT NULL CHECK (production_duration > 0 AND production_duration <= 24.0),
    machine_id          VARCHAR(16) NOT NULL,
    operator_id         VARCHAR(16) NOT NULL
);

CREATE TABLE quality_inspections (
    inspection_id       VARCHAR(24) PRIMARY KEY,
    production_id       VARCHAR(24) NOT NULL REFERENCES production (production_id) ON DELETE CASCADE,
    product_id          VARCHAR(24) NOT NULL,
    inspection_date     DATE        NOT NULL,
    defect_type         VARCHAR(64) NOT NULL,
    defect_severity     VARCHAR(16) NOT NULL CHECK (defect_severity IN ('Critical', 'Major', 'Minor', 'None')),
    inspection_status   VARCHAR(16) NOT NULL CHECK (inspection_status IN ('Pass', 'Fail', 'Rework')),
    defect_count        INTEGER     NOT NULL CHECK (defect_count >= 0)
);

CREATE TABLE suppliers (
    supplier_delivery_id    SERIAL PRIMARY KEY,
    supplier_id             VARCHAR(16)  NOT NULL,
    supplier_name           VARCHAR(120) NOT NULL,
    component_name          VARCHAR(120) NOT NULL,
    delivery_date           DATE         NOT NULL,
    expected_delivery_date  DATE         NOT NULL,
    quantity_ordered        INTEGER      NOT NULL CHECK (quantity_ordered > 0),
    quantity_received       INTEGER      NOT NULL CHECK (quantity_received >= 0),
    quality_rating          NUMERIC(5, 2) NOT NULL CHECK (quality_rating >= 0 AND quality_rating <= 100)
);

CREATE TABLE machine_performance (
    telemetry_id        SERIAL PRIMARY KEY,
    machine_id          VARCHAR(16)  NOT NULL,
    factory_id          VARCHAR(16)  NOT NULL REFERENCES factories (factory_id) ON UPDATE CASCADE,
    operating_hours     NUMERIC(5, 2) NOT NULL CHECK (operating_hours >= 0 AND operating_hours <= 24.0),
    downtime_hours      NUMERIC(5, 2) NOT NULL CHECK (downtime_hours >= 0 AND downtime_hours <= 24.0),
    maintenance_date    DATE          NOT NULL,
    temperature         NUMERIC(6, 2) NOT NULL CHECK (temperature >= 0 AND temperature <= 130.0),
    vibration_level     NUMERIC(6, 2) NOT NULL CHECK (vibration_level >= 0 AND vibration_level <= 15.0),
    machine_status      VARCHAR(24)   NOT NULL CHECK (machine_status IN ('Operational', 'Maintenance', 'Degraded', 'Offline'))
);

-- Indexes for high-frequency analytical joins and date/factory filters
CREATE INDEX idx_production_factory_date ON production (factory_id, production_date);
CREATE INDEX idx_production_line_shift   ON production (factory_id, production_line, shift);
CREATE INDEX idx_production_product      ON production (product_id);
CREATE INDEX idx_production_machine      ON production (machine_id);

CREATE INDEX idx_inspections_prod_id     ON quality_inspections (production_id);
CREATE INDEX idx_inspections_date_type   ON quality_inspections (inspection_date, defect_type);

CREATE INDEX idx_suppliers_id_date       ON suppliers (supplier_id, delivery_date);
CREATE INDEX idx_suppliers_component     ON suppliers (component_name);

CREATE INDEX idx_machine_factory_date    ON machine_performance (factory_id, maintenance_date);
CREATE INDEX idx_machine_id_status       ON machine_performance (machine_id, machine_status);
