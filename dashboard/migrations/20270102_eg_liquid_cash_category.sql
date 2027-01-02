-- EG Adams: one more category of EG's own, "Liquid Cash" (cash withdrawn for
-- everyday spending), between Tithes and Offering and Personal.
--
-- Needs 20261228_eg_org_categories.sql first.  Run against eg_adams_finance only.
-- It adds one row and changes none; a second run adds nothing.
--
-- UNDO: refile every transaction and expense that uses the new id, take the id
-- out of EG's vendor-key file, and only then delete the row.
-- One run at a time: a second run waits 10 seconds for the first, then stops here with
-- error 1242, before it changes anything.  The lock goes when the session ends.
SELECT IF(GET_LOCK('eg_adams_categories', 10) = 1, 'yes', (SELECT 1 UNION ALL SELECT 2)) AS only_run;

INSERT INTO eg_adams_finance.categories
    (parent_id, name, kind, is_active, org_id,
     is_report_category, is_selectable, display_order,
     report_label, report_bg, report_fg, css_class)
SELECT NULL, seed.name, 'EXPENSE', 1, 3, 1, 1, 108,
       seed.name, '#3FBFAD', '#000000', 'cat-eg-liquid-cash'
FROM (SELECT 'Liquid Cash' name) seed
WHERE NOT EXISTS (
  SELECT 1 FROM eg_adams_finance.categories existing
  WHERE existing.org_id = 3 AND existing.name = seed.name
);
