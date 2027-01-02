-- EG Adams: "Housing/Utilities" gives way to three bills of their own, and
-- "Money Transfer" is added for money moved between accounts.
--
-- Housing/Utilities is switched off, not deleted: it is no longer offered, and
-- its row and id stay.  Nothing was filed under it when this was written.
-- Money Transfer is marked as left out of spending totals, like the older
-- "Money Movement" rows.  The table has no transfer kind, so its kind is EXPENSE.
--
-- Needs 20261228_eg_org_categories.sql first.  Run against eg_adams_finance only.
-- A second run changes nothing.
--
-- UNDO: refile every transaction and expense under the four new ids, take them
-- out of EG's vendor-key file, delete those rows, then set is_active and
-- is_selectable back to 1 on Housing/Utilities.
-- One run at a time: a second run waits 10 seconds for the first, then stops here with
-- error 1242, before it changes anything.  The lock goes when the session ends.
SELECT IF(GET_LOCK('eg_adams_categories', 10) = 1, 'yes', (SELECT 1 UNION ALL SELECT 2)) AS only_run;

UPDATE eg_adams_finance.categories
SET is_active = 0, is_selectable = 0
WHERE org_id = 3 AND name = 'Housing/Utilities';

INSERT INTO eg_adams_finance.categories
    (parent_id, name, kind, is_active, org_id,
     is_report_category, is_selectable, display_order,
     report_label, report_bg, report_fg, css_class, excluded_from_nonprofit_totals)
SELECT NULL, seed.name, 'EXPENSE', 1, 3, 1, 1, seed.display_order,
       seed.name, seed.report_bg, seed.report_fg, seed.css_class, seed.excluded
FROM (
  SELECT 'Gas Bill' name, 52 display_order, '#D99694' report_bg, '#000000' report_fg, 'cat-eg-gas-bill' css_class, 0 excluded
  UNION ALL SELECT 'Electric Bill', 54, '#FFD34D', '#000000', 'cat-eg-electric-bill', 0
  UNION ALL SELECT 'Water - Sewer Bill', 56, '#5B9BD5', '#000000', 'cat-eg-water-sewer-bill', 0
  UNION ALL SELECT 'Money Transfer', 130, '#7A5BA6', '#FFFFFF', 'cat-eg-money-transfer', 1
) seed
WHERE NOT EXISTS (
  SELECT 1 FROM eg_adams_finance.categories existing
  WHERE existing.org_id = 3 AND existing.name = seed.name
);
