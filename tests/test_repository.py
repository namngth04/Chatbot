from src.tools.repository import KnowledgeRepository


def test_search_policies_returns_results():
    repo = KnowledgeRepository()
    results = repo.search_policies("thứ bảy", limit=2)
    assert results, "Expected at least one policy result"
    assert any("Nội" in item["title"] or "Chính" in item["title"] for item in results)


def test_find_employee_matches_partial_name():
    repo = KnowledgeRepository()
    employees = repo.find_employee("Nguyễn")
    assert employees, "Expected to find employee with name containing 'Nguyễn'"
    assert any("Nguyễn" in emp["name"] for emp in employees)

