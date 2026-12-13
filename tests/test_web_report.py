import json

import pytest

from sovittu.outputs import web_report


def test_embed_escapes_and_fills_the_slot():
    page = '<html><script type="application/json" id="sovittu-data">null</script></html>'
    out = web_report.embed(page, {"text": "</script><script>alert(1)</script>"})
    inner = out.split('id="sovittu-data">', 1)[1].rsplit("</script>", 1)[0]
    assert "<" not in inner and json.loads(inner) == {"text": "</script><script>alert(1)</script>"}
    with pytest.raises(ValueError):
        web_report.embed("<html></html>", {})


def test_packaged_story_page_has_the_slot():
    page = web_report.page()
    assert web_report.SLOT.search(page)
    assert "Content-Security-Policy" in page
