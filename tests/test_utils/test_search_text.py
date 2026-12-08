

def test_raw_tag_query_turns_an_editor_alias_into_the_stored_tag():
    from utils.search_text import find_smart_matches, raw_tag_query
    mappings = {"{F:Link}": "{escape:0:0000}"}
    query = raw_tag_query("{F:Link}", mappings)
    assert query == "{escape:0:0000}"
    assert find_smart_matches("Ale {escape:0:0000} urjatuvav", query)
    assert raw_tag_query("plain", mappings) == "plain" and raw_tag_query("{F:Link}", {}) == "{F:Link}"
