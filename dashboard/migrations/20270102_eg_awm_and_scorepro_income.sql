-- EG Adams: "Income" becomes two categories, by who paid.
--   AWM Income       payments from All Web N Mobile: the old "Income" row renamed,
--                    so its id, and everything filed under it, stays put.
--   ScorePro Income  a new row just after it.
--
-- Needs 20261228_eg_org_categories.sql first; running that file again later is
-- safe, it does not bring "Income" back.  Run against eg_adams_finance only.
-- A second run changes nothing.
--
-- UNDO: refile every transaction and expense under ScorePro Income, take its id
-- out of EG's vendor-key file, delete that row, then set the AWM Income row's
-- name and report_label back to 'Income' and its css_class to 'cat-eg-income'.
UPDATE eg_adams_finance.categories
SET name = 'AWM Income', report_label = 'AWM Income', css_class = 'cat-eg-awm-income'
WHERE org_id = 3 AND name = 'Income';

INSERT INTO eg_adams_finance.categories
    (parent_id, name, kind, is_active, org_id,
     is_report_category, is_selectable, display_order,
     report_label, report_bg, report_fg, css_class)
SELECT NULL, seed.name, 'INCOME', 1, 3, 1, 1, 125,
       seed.name, '#1F7A5C', '#FFFFFF', 'cat-eg-scorepro-income'
FROM (SELECT 'ScorePro Income' name) seed
WHERE NOT EXISTS (
  SELECT 1 FROM eg_adams_finance.categories existing
  WHERE existing.org_id = 3 AND existing.name = seed.name
);
