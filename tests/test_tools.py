import pytest

from src.tools.internal_tools import (
    HRDirectoryTool,
    PolicyLookupTool,
    ProcessGuideTool,
)


@pytest.mark.asyncio
async def test_policy_lookup_tool_returns_metadata():
    tool = PolicyLookupTool()
    result = await tool.execute(query="nghỉ", limit=3)
    assert result["metadata"]["source"] == "policies"
    assert result["metadata"]["count"] >= 1


@pytest.mark.asyncio
async def test_process_guide_tool_returns_results():
    tool = ProcessGuideTool()
    result = await tool.execute(query="onboarding", limit=2)
    assert result["metadata"]["source"] == "processes"
    assert result["metadata"]["count"] >= 1


@pytest.mark.asyncio
async def test_hr_directory_tool_finds_employee():
    tool = HRDirectoryTool()
    result = await tool.execute(employee="Nguyễn")
    employees = result["results"]["employees"]
    assert employees
    assert any("Nguyễn" in emp["name"] for emp in employees)

