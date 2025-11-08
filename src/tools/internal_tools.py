from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from spoon_ai.tools.base import BaseTool, ToolFailure
from spoon_ai.tools.tool_manager import ToolManager

from .repository import repository

logger = logging.getLogger(__name__)


class PolicyLookupTool(BaseTool):
    name: str = "policy_lookup"
    description: str = "Tra cứu nội quy, chính sách nội bộ theo từ khóa."
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Từ khóa nội dung cần tra cứu (ví dụ: nghỉ thứ bảy, bảo mật).",
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 10,
                "default": 5,
                "description": "Số lượng kết quả tối đa cần trả về.",
            },
        },
        "required": ["query"],
        "additionalProperties": False,
    }

    async def execute(self, query: str, limit: int = 5) -> Dict[str, Any]:
        results = repository.search_policies(query, limit)
        return {
            "query": query,
            "results": results,
            "metadata": {"count": len(results), "source": "policies"},
        }


class ProcessGuideTool(BaseTool):
    name: str = "process_guide"
    description: str = "Tìm kiếm quy trình, hướng dẫn nội bộ."
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Từ khóa quy trình (ví dụ: xin nghỉ phép, onboarding).",
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 10,
                "default": 5,
                "description": "Số lượng kết quả tối đa cần trả về.",
            },
        },
        "required": ["query"],
        "additionalProperties": False,
    }

    async def execute(self, query: str, limit: int = 5) -> Dict[str, Any]:
        results = repository.search_processes(query, limit)
        return {
            "query": query,
            "results": results,
            "metadata": {"count": len(results), "source": "processes"},
        }


class HRDirectoryTool(BaseTool):
    name: str = "hr_directory"
    description: str = "Tra cứu nhân sự hoặc thông tin phòng ban."
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "employee": {
                "type": "string",
                "description": "Tên hoặc từ khóa để tìm nhân sự.",
            },
            "department_code": {
                "type": "string",
                "description": "Mã phòng ban (ví dụ: HR, SALE, ENG).",
            },
        },
        "anyOf": [
            {"required": ["employee"]},
            {"required": ["department_code"]},
        ],
        "additionalProperties": False,
    }

    async def execute(
        self,
        employee: Optional[str] = None,
        department_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not employee and not department_code:
            raise ToolFailure("Cần cung cấp 'employee' hoặc 'department_code'.")

        data = repository.load_hr_directory()
        employees: List[Dict[str, Any]] = []
        department: Optional[Dict[str, Any]] = None

        if employee:
            employees = repository.find_employee(employee)
            if not employees:
                logger.info("Không tìm thấy nhân sự cho từ khóa '%s'", employee)

        if department_code:
            department = repository.get_department(department_code)
            if not department:
                logger.info("Không tìm thấy phòng ban với mã '%s'", department_code)

        return {
            "query": {"employee": employee, "department_code": department_code},
            "results": {
                "employees": employees,
                "department": department,
                "directory": data if not employees and not department else None,
            },
            "metadata": {
                "employee_count": len(employees),
                "has_department": department is not None,
            },
        }


def build_internal_tool_manager() -> ToolManager:
    """Tạo ToolManager gồm các tool nội bộ dạng SpoonAI BaseTool."""
    tools: List[BaseTool] = [
        PolicyLookupTool(),
        ProcessGuideTool(),
        HRDirectoryTool(),
    ]
    return ToolManager(tools)

