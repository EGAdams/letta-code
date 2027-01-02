-- EG Adams: one more category of EG's own, "Medical Expense",
-- between Gym Membership and Tithes and Offering.
--
-- Needs 20261228_eg_org_categories.sql first.  Run against eg_adams_finance only.
-- It adds one row and changes none; a second run adds nothing.
--
-- UNDO: refile every transaction and expense that uses the new id, take the id
-- out of EG's vendor-key file, and only then delete the row.
INSERT INTO eg_adams_finance.categories
    (parent_id, name, kind, is_active, org_id,
     is_report_category, is_selectable, display_order,
     report_label, report_bg, report_fg, css_class)
SELECT NULL, seed.name, 'EXPENSE', 1, 3, 1, 1, 106,
       seed.name, '#E8578A', '#000000', 'cat-eg-medical-expense'
FROM (SELECT 'Medical Expense' name) seed
WHERE NOT EXISTS (
  SELECT 1 FROM eg_adams_finance.categories existing
  WHERE existing.org_id = 3 AND existing.name = seed.name
);
