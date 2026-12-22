\set ON_ERROR_STOP on
\timing on

SET statement_timeout = 0;
SET maintenance_io_concurrency = 32;

ANANALYZE (VERBOSE, BUFFER_USAGE_LIMIT '256MB')
    Variant.Variant;