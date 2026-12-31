from finance.eg_bank_attribution import MappedBankAttribution, load_bank_attribution


def test_attributes_last_four_digits_before_pdf():
    attribution = MappedBankAttribution({"0000": "Chase"})
    assert attribution.bank_for("/tmp/december-january-0000.pdf") == "Chase"
    assert attribution.bank_for("december-january-9999.pdf") == ""
    assert attribution.bank_for("not-a-pdf") == ""


def test_missing_or_malformed_map_is_empty(tmp_path):
    assert load_bank_attribution(tmp_path / "missing.json").bank_for("x-0000.pdf") == ""
    path = tmp_path / "bad.json"
    path.write_text("[]", encoding="utf-8")
    assert load_bank_attribution(path).bank_for("x-0000.pdf") == ""
