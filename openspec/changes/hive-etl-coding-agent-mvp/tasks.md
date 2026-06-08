## 1. Project Structure and Agent Rules

- [x] 1.1 Create the MVP project directories for skills, semantic-registry, runs, tools, validation, integrations, and tests
- [x] 1.2 Add AGENTS.md with the Hive ETL coding agent workflow, safety boundaries, artifact requirements, and non-goals
- [x] 1.3 Add run artifact templates for request, intent, context pack, ETL plan, validation report, scheduler draft, and final delivery summary

## 2. Semantic Registry

- [x] 2.1 Define YAML schemas and example files for domains, Hive table cards, metrics, joins, and examples
- [x] 2.2 Seed the registry with minimal app behavior log cleaning and daily metric aggregation examples
- [x] 2.3 Implement registry loading and lookup utilities for tables, fields, metrics, joins, warnings, and examples
- [x] 2.4 Implement context pack assembly from registry data and optional Hive physical metadata
- [x] 2.5 Implement semantic patch draft generation for missing or newly discovered table and metric definitions

## 3. Hive ETL Workflow

- [x] 3.1 Implement run ID creation and run directory initialization with the required artifact structure
- [x] 3.2 Implement request-to-intent artifact generation for Hive ETL development tasks
- [x] 3.3 Implement ETL plan generation using the assembled semantic context pack
- [x] 3.4 Implement purpose-specific SQL artifact generation for probe, target DDL, partition insert, validation, and reconciliation SQL
- [x] 3.5 Implement final delivery artifact generation for engineer review without automatic production deployment

## 4. SQL Safety Validation

- [x] 4.1 Implement Hive SQL parsing and validation report output
- [x] 4.2 Add hard gates for dangerous operations including DROP, ALTER, DELETE, UPDATE, and unreviewed production INSERT OVERWRITE
- [x] 4.3 Add hard gate for missing partition filters on configured large partitioned Hive tables
- [x] 4.4 Add hard gate for joins without ON or USING conditions
- [x] 4.5 Add soft warnings for unknown metrics, unknown joins, wide partition scans, possible skew, and incomplete semantic coverage
- [x] 4.6 Add tests covering hard gate failures, soft warnings, and valid SQL pass cases

## 5. Zeppelin Validation Integration

- [x] 5.1 Implement Zeppelin client configuration and a safe stub mode for local development
- [x] 5.2 Implement SQL submission for probe and validation SQL after hard safety gates pass
- [x] 5.3 Persist Zeppelin status, sample output, row count when available, errors, and notebook or paragraph references in validation artifacts
- [x] 5.4 Implement bounded repair-attempt tracking per run stage
- [x] 5.5 Add tests or fixtures for successful execution, execution error capture, and repair limit exhaustion

## 6. DolphinScheduler Drafts

- [x] 6.1 Define the MVP DolphinScheduler task draft format
- [x] 6.2 Implement task draft generation from final SQL, ETL plan inputs, bizdate parameter, retry policy, and owner placeholder
- [x] 6.3 Implement upstream dependency suggestions from source Hive tables and semantic context when available
- [x] 6.4 Ensure scheduler generation only writes draft artifacts and never publishes or modifies workflows
- [x] 6.5 Add tests for draft content and no-publish behavior

## 7. End-to-End MVP Scenarios

- [x] 7.1 Add an end-to-end fixture for app behavior log cleaning from ODS to DWD
- [x] 7.2 Add an end-to-end fixture for daily metric aggregation from DWD to DWS or ADS
- [x] 7.3 Add an end-to-end fixture for generating a DolphinScheduler draft from final Hive SQL
- [x] 7.4 Verify each scenario produces the expected run artifacts, validation outputs, scheduler drafts, and semantic patches
