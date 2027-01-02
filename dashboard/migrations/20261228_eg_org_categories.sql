-- EG Adams category migration.
--
-- Run this file against eg_adams_finance while the application is stopped:
--   mysql --database=eg_adams_finance < 20261228_eg_org_categories.sql
--
-- This migration is deliberately schema-scoped.  Do not run it against
-- nonprofit_finance (ROL) or use it as a cross-tenant categories migration.
-- Existing category IDs and category_id references are never rewritten.
--
-- EG's live database already has it.  Every org 3 file was also run twice, in
-- order, on an empty MySQL 8.4 server (tests/test_eg_categorize.py runs the
-- INSERTs in SQLite).  Anywhere else, try it first on a restored copy.
-- Also tried on a throwaway MySQL 8.4.13 (2027-01-02, made-up rows): stopped after
-- each step and between every pair of files, then run again, it ends in the same
-- 21 rows; an error inside the INSERT leaves no seed behind; and the undo below
-- gives back the exact old table, after which the files run again cleanly.
--
-- BEFORE
--   1. Back up eg_adams_finance and EG's vendor-key file.
--   2. Check that categories has every column the INSERT below names, and read
--      the foreign keys on transactions.category_id and expenses.category_id.
--   3. Save the id and category_id of every org 3 transaction and expense: the
--      undo below needs them.
--
-- LOCKS
--   ALTER TABLE and CREATE INDEX wait for every open transaction on categories,
--   and every later query on it waits behind them.  Stop the dashboard and EG's
--   intake jobs first.  This session gives up after 10 seconds (the server's
--   default is a year); find who holds the lock and run the file again.
--   Run it with mysql and without --force, so that a second run at the same
--   moment stops at the lock below and seeds nothing.
--   DDL commits by itself, so a failure part way leaves the earlier steps done;
--   running the file again finishes the rest.
--
-- AFTER
--   On a first run, exactly 12 rows with org_id = 3 and no name twice; every older row unchanged
--   with org_id NULL; a second run adds nothing.
--
-- UNDO, in this order (stop the dashboard and EG's intake jobs first)
--   1. Restore the dashboard code from before this change.
--   2. Refile every transaction and expense that uses a new id, from the list
--      saved above, or to NULL where nothing was filed before:
--        SELECT id FROM categories WHERE org_id = 3;
--      Also take the new ids out of EG's vendor-key file.  Check that no
--      transaction, expense or category still points at one of them.
--   3. Delete the seeds:  DELETE FROM categories WHERE org_id = 3;
--      Never before step 2.  Where the transactions key is ON DELETE SET NULL,
--      as it is in the ROL schema, that would silently clear EG's categories.
--   4. ALTER TABLE categories DROP INDEX categories_org_active_idx;
--   5. ALTER TABLE categories DROP COLUMN org_id;
SET SESSION lock_wait_timeout = 10;
USE eg_adams_finance;

-- One run at a time: a second run waits 10 seconds for the first, then stops here with
-- error 1242, before it changes anything.  The lock goes when the session ends.
SELECT IF(GET_LOCK('eg_adams_categories', 10) = 1, 'yes', (SELECT 1 UNION ALL SELECT 2)) AS only_run;

-- Operator-visible preflight.  The USE above makes the DDL target explicit;
-- this result should be recorded with the migration run evidence.
SELECT DATABASE() AS migration_database;

-- MySQL 8.4 has no ADD COLUMN IF NOT EXISTS / CREATE INDEX IF NOT EXISTS.
-- These INFORMATION_SCHEMA guards are intentionally separate so a partially
-- completed run can be safely resumed.  Run with the application stopped to
-- avoid a metadata race while the ALTER statements acquire their locks.
SET @add_org_id = (
  SELECT IF(COUNT(*) = 0,
            'ALTER TABLE eg_adams_finance.categories ADD COLUMN org_id INT NULL',
            'SELECT 1')
  FROM INFORMATION_SCHEMA.COLUMNS
  WHERE TABLE_SCHEMA = 'eg_adams_finance'
    AND TABLE_NAME = 'categories'
    AND COLUMN_NAME = 'org_id'
);
PREPARE add_org_id FROM @add_org_id;
EXECUTE add_org_id;
DEALLOCATE PREPARE add_org_id;

SET @add_org_active_index = (
  SELECT IF(COUNT(*) = 0,
            'CREATE INDEX categories_org_active_idx ON eg_adams_finance.categories (org_id, is_active)',
            'SELECT 1')
  FROM INFORMATION_SCHEMA.STATISTICS
  WHERE TABLE_SCHEMA = 'eg_adams_finance'
    AND TABLE_NAME = 'categories'
    AND INDEX_NAME = 'categories_org_active_idx'
);
PREPARE add_org_active_index FROM @add_org_active_index;
EXECUTE add_org_active_index;
DEALLOCATE PREPARE add_org_active_index;

-- The live EG and ROL schemas both support only EXPENSE and INCOME.  Transfer
-- is not a supported kind, so transfers are intentionally not seeded here.
-- Existing transfer/accounting semantics and historical rows remain untouched.
INSERT INTO eg_adams_finance.categories
    (parent_id, name, kind, is_active, org_id,
     is_report_category, is_selectable, display_order,
     report_label, report_bg, report_fg, css_class)
SELECT NULL, seed.name, seed.kind, 1, 3, 1, 1, seed.display_order,
       seed.name, seed.report_bg, seed.report_fg, seed.css_class
FROM (
  SELECT 'Groceries' name, 'EXPENSE' kind, 10 display_order, '#A9D18E' report_bg, '#000000' report_fg, 'cat-eg-groceries' css_class
  UNION ALL SELECT 'Restaurants/Food', 'EXPENSE', 20, '#F4F199', '#000000', 'cat-eg-restaurants-food'
  UNION ALL SELECT 'Gas/Fuel', 'EXPENSE', 30, '#F4B683', '#000000', 'cat-eg-gas-fuel'
  UNION ALL SELECT 'Auto/Transportation', 'EXPENSE', 40, '#B8CCE4', '#000000', 'cat-eg-auto-transportation'
  UNION ALL SELECT 'Housing/Utilities', 'EXPENSE', 50, '#DDD9C4', '#000000', 'cat-eg-housing-utilities'
  UNION ALL SELECT 'Internet Service', 'EXPENSE', 60, '#95B3D7', '#000000', 'cat-eg-internet-service'
  UNION ALL SELECT 'T-Mobile/Mobile Phone Service', 'EXPENSE', 70, '#F4B6C2', '#000000', 'cat-eg-mobile-phone'
  UNION ALL SELECT 'Business Subscriptions/Software', 'EXPENSE', 80, '#CCC0DA', '#000000', 'cat-eg-business-software'
  UNION ALL SELECT 'Web Hosting', 'EXPENSE', 90, '#DCE6F1', '#000000', 'cat-eg-web-hosting'
  UNION ALL SELECT 'Business Supplies/Equipment', 'EXPENSE', 100, '#FCD5B4', '#000000', 'cat-eg-business-supplies'
  UNION ALL SELECT 'Personal', 'EXPENSE', 110, '#6B6338', '#FFFFFF', 'cat-eg-personal'
  UNION ALL SELECT 'Income', 'INCOME', 120, '#35649A', '#FFFFFF', 'cat-eg-income'
) seed
WHERE NOT EXISTS (
  SELECT 1 FROM eg_adams_finance.categories existing
  WHERE existing.org_id = 3 AND existing.name = seed.name
)
-- 20270102_eg_awm_and_scorepro_income.sql renames "Income"; a later run of this file must not add it back.
AND NOT (seed.name = 'Income' AND EXISTS (
  SELECT 1 FROM eg_adams_finance.categories renamed
  WHERE renamed.org_id = 3 AND renamed.name = 'AWM Income'
));

-- No UPDATE is intentional: older categories keep org_id NULL, so rows filed
-- under them keep their IDs and labels, and none of them can be picked again.
