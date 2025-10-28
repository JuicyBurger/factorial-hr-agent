"""
Tool schemas and definitions for Factorial HR operations
"""
from typing import Dict, Any

# Tool schemas for Factorial HR operations
TOOL_SCHEMAS = {
    "toggle_clock": {
        "type": "function",
        "function": {
            "name": "toggle_clock",
            "description": "Toggle clock in/out for an employee's shift. The API automatically determines whether to clock in or clock out based on current shift state. Provide 'employee_id' or use 'search' to find the employee. Default location_type is 'office'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string",
                        "description": "Numeric employee ID. If unknown, use 'search' instead."
                    },
                    "search": {
                        "type": "string",
                        "description": "Employee name or email to resolve the ID when 'employee_id' is unknown."
                    },
                    "clock_time": {
                        "type": "string",
                        "description": "ISO8601 timestamp. IMPORTANT: Leave empty or omit to use current time. Only provide if user explicitly specifies a past/future time."
                    },
                    "location_type": {
                        "type": "string",
                        "enum": ["office", "business_trip", "work_from_home"],
                        "description": "Place where user clocked in/out"
                    },
                    "lat": {
                        "type": "number",
                        "description": "Latitude for GPS location"
                    },
                    "lng": {
                        "type": "number", 
                        "description": "Longitude for GPS location"
                    },
                    "note": {
                        "type": "string",
                        "description": "Optional note for the clock action"
                    }
                },
                "required": []
            }
        }
    },
    
    "get_today_shift_status": {
        "type": "function",
        "function": {
            "name": "get_today_shift_status",
            "description": "Get today's attendance status for the authenticated user.",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    
    "whois": {
        "type": "function",
        "function": {
            "name": "whois",
            "description": "Find an employee by name or email in the company directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Name or email to search for"
                    }
                },
                "required": ["query"]
            }
        }
    },
    
    "list_employees": {
        "type": "function",
        "function": {
            "name": "list_employees",
            "description": "List all employees or search for specific ones. Supports multiple search criteria including IDs, emails, names, teams, locations, and more. Use this when you need to find employee IDs or get an overview of the workforce.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Filter by specific employee IDs (e.g., [1877374, 2194377])"
                    },
                    "access_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Filter by employee access IDs"
                    },
                    "emails": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Filter by specific email addresses (e.g., ['dave@example.com', 'john@example.com'])"
                    },
                    "full_text_name": {
                        "type": "string",
                        "description": "Full-text search in employee names (e.g., 'Dave gunalan' or 'John')"
                    },
                    "name_starts_with": {
                        "type": "string",
                        "description": "Filter employees whose name starts with this string (e.g., 'Da' for Dave)"
                    },
                    "legal_entity_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Filter by legal entity/company IDs"
                    },
                    "team_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Filter by team IDs"
                    },
                    "location_ids": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Filter by location/office IDs"
                    },
                    "only_active": {
                        "type": "boolean",
                        "description": "If true, only return active employees. If false, include terminated employees (default: false)"
                    },
                    "only_managers": {
                        "type": "boolean",
                        "description": "If true, only return employees who are managers (default: false)"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of employees to return (default: 20, max: 100)"
                    }
                },
                "required": []
            }
        }
    },
    
    "get_employee_details": {
        "type": "function",
        "function": {
            "name": "get_employee_details",
            "description": "Get detailed information about a specific employee. If you don't know the numeric employee_id, use the 'search' parameter with their name or email to auto-resolve it. Never guess or use names as IDs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_id": {
                        "type": "string",
                        "description": "Numeric employee ID (e.g., '1877374'). Do NOT put names here."
                    },
                    "search": {
                        "type": "string",
                        "description": "Employee name or email to search for when ID is unknown (e.g., 'Dave gunalan' or 'dave@example.com')"
                    }
                },
                "required": []
            }
        }
    },
    
    "get_attendance_history": {
        "type": "function",
        "function": {
            "name": "get_attendance_history",
            "description": "Get attendance history for a specific date range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {
                        "type": "string",
                        "description": "Start date in YYYY-MM-DD format"
                    },
                    "end_date": {
                        "type": "string",
                        "description": "End date in YYYY-MM-DD format"
                    }
                },
                "required": ["start_date", "end_date"]
            }
        }
    }
}

# Tool descriptions for embedding (used by router)
TOOL_DESCRIPTIONS = {
    "toggle_clock": "Toggle clock in or clock out for an employee's shift. Automatically determines whether to clock in or out based on current state. Use for any clock in/out intents.",
    "get_today_shift_status": "Get today's attendance status for the authenticated user.",
    "whois": "Find an employee by name or email in the company directory.",
    "list_employees": "List employees in the company directory with optional filtering.",
    "get_employee_details": "Get detailed information about a specific employee.",
    "get_attendance_history": "Get attendance history for a specific date range."
}

# Tool usage examples for better embedding
TOOL_EXAMPLES = {
    "toggle_clock": [
        "clock me in now",
        "clock out with note: field visit",
        "clock in at 9am with GPS location",
        "punch in for the day",
        "I'm starting work",
        "End my shift please",
        "Clock me out, I'm done for today"
    ],
    "get_today_shift_status": [
        "what's my attendance today",
        "am I clocked in",
        "show my current shift status",
        "check my attendance",
        "when did I clock in today",
        "what time did I start"
    ],
    "whois": [
        "who is John Smith",
        "find employee with email john@company.com",
        "look up Sarah Johnson",
        "search for employee Mike",
        "who is Dave gunalan",
        "find Hellen Testing"
    ],
    "list_employees": [
        "show all employees",
        "list team members",
        "who works in the company",
        "show employees in engineering",
        "fetch me all the available employees",
        "list everyone in the company",
        "show only active employees",
        "who are the managers",
        "list employees whose name starts with D",
        "find employees in team 5",
        "show employees at Berlin office",
        "get employees with emails john@example.com and jane@example.com"
    ],
    "get_employee_details": [
        "show details for employee 123",
        "get info about John",
        "employee profile for Sarah",
        "give me Dave gunalan details",
        "what's Hellen's email address",
        "show me employee ID 1877374",
        "tell me about Ina Conway"
    ],
    "get_attendance_history": [
        "show my attendance for last week",
        "attendance history from Jan 1 to Jan 31",
        "my time records for this month",
        "get attendance from 2024-01-01 to 2024-01-31",
        "show clock in/out history"
    ]
}
