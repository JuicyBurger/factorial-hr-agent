"""
Tool executors for Factorial HR operations
Handles API calls to Factorial with proper error handling and validation
Supports both OAuth and API key authentication
"""
import os
import json
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional
import httpx
from pydantic import BaseModel, ValidationError
from config.settings import Settings
from auth.oauth import get_factorial_token

settings = Settings()

class ToolExecutor:
    """Executor for Factorial HR tool operations"""
    
    def __init__(self, factorial_api_base: str, use_api_key: bool = False, api_key: Optional[str] = None):
        self.api_base = factorial_api_base.rstrip('/')
        self.client = httpx.AsyncClient(timeout=30.0)
        self.use_api_key = use_api_key
        self.api_key = api_key
    
    # Helpers for parameter normalization
    def _to_bool(self, value: Any, default: bool = False) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return default
        return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}
    
    def _to_int_list(self, value: Any) -> Optional[list]:
        if value is None:
            return None
        seq = value if isinstance(value, list) else [value]
        result = []
        for item in seq:
            if item is None or str(item).strip() == "":
                continue
            try:
                result.append(int(item))
            except Exception:
                # Skip non-int values silently to avoid breaking the request
                continue
        return result or None
    
    def _to_str_list(self, value: Any) -> Optional[list]:
        if value is None:
            return None
        seq = value if isinstance(value, list) else [value]
        result = [str(item).strip() for item in seq if str(item).strip()]
        return result or None
    
    def _get_auth_headers(self, token: Optional[str] = None, request_id: str = None) -> Dict[str, str]:
        """Get authentication headers based on auth mode"""
        headers = {}
        
        if self.use_api_key and self.api_key:
            # API key mode (staging/testing)
            headers["x-api-key"] = self.api_key
        elif token:
            # OAuth mode (production)
            headers["Authorization"] = f"Bearer {token}"
        
        if request_id:
            headers["X-Request-ID"] = request_id
        
        return headers
    
    async def execute_tool(self, tool_name: str, args: Dict[str, Any], user_id: str) -> Dict[str, Any]:
        """Execute a tool with the given arguments"""
        try:
            # Generate request ID for idempotency
            request_id = str(uuid.uuid4())
            
            # Get authentication token (only needed for OAuth mode)
            token = None
            if not self.use_api_key:
                token = await get_factorial_token(user_id)
            
            # Route to appropriate executor
            if tool_name == "toggle_clock":
                return await self._execute_toggle_clock(args, token, request_id)
            elif tool_name == "get_today_shift_status":
                return await self._execute_get_shift_status(args, token, request_id)
            elif tool_name == "whois":
                return await self._execute_whois(args, token, request_id)
            elif tool_name == "list_employees":
                return await self._execute_list_employees(args, token, request_id)
            elif tool_name == "get_employee_details":
                return await self._execute_get_employee_details(args, token, request_id)
            elif tool_name == "get_attendance_history":
                return await self._execute_get_attendance_history(args, token, request_id)
            else:
                raise ValueError(f"Unknown tool: {tool_name}")
                
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "message": f"Failed to execute {tool_name}: {str(e)}"
            }
    
    async def _execute_toggle_clock(self, args: Dict[str, Any], token: str, request_id: str) -> Dict[str, Any]:
        """Execute toggle clock operation with employee resolution"""
        try:
            # Resolve employee_id or ask for clarification
            employee_id = str(args.get("employee_id", "")).strip()
            search_query = (args.get("search") or args.get("name") or args.get("email") or "").strip()
            
            if not employee_id.isdigit():
                if not search_query:
                    return {
                        "success": False,
                        "message": "Please provide the employee's name or email to clock in/out.",
                        "needs": {"field": "employee_id", "type": "integer", "or": "search"}
                    }
                # Search for employee
                search_params = {
                    "full_text_name": search_query,
                    "limit": 10,
                    "only_active": False,
                    "only_managers": False
                }
                if "@" in search_query:
                    search_params["emails[]"] = [search_query]
                    del search_params["full_text_name"]
                search_response = await self.client.get(
                    f"{self.api_base}/resources/employees/employees",
                    headers=self._get_auth_headers(token, request_id),
                    params=search_params
                )
                if search_response.status_code >= 400:
                    error_data = search_response.json() if search_response.content else {}
                    raise Exception(f"Employee search failed: {error_data}")
                search_data = search_response.json() if search_response.content else {}
                matches = search_data.get("data", []) if isinstance(search_data, dict) else []
                if not matches:
                    return {"success": False, "message": f"No employee found for '{search_query}'.", "data": []}
                if len(matches) > 1:
                    choices = [{
                        "id": emp.get("id"),
                        "full_name": emp.get("full_name", "Unknown"),
                        "email": emp.get("email", "")
                    } for emp in matches[:5]]
                    return {
                        "success": False,
                        "message": f"Found {len(matches)} employees matching '{search_query}'. Please specify the ID to proceed.",
                        "data": choices,
                        "needs": {"field": "employee_id", "type": "integer"}
                    }
                employee_id = str(matches[0].get("id", ""))
            
            # Prepare request body
            body: Dict[str, Any] = {
                "employee_id": int(employee_id)
            }
            
            # Handle clock_time (default to now if not provided)
            clock_time = args.get("clock_time")
            if not clock_time or (isinstance(clock_time, str) and clock_time.lower() == "now"):
                clock_time = datetime.now(timezone.utc).isoformat()
            body["clock_time"] = clock_time
            
            # Location type with default
            location_type = args.get("location_type") or "office"
            if location_type not in {"office", "business_trip", "work_from_home"}:
                location_type = "office"
            body["location_type"] = location_type
            
            # Optional geolocation and note
            if "lat" in args and args["lat"] is not None:
                body["lat"] = float(args["lat"])
            if "lng" in args and args["lng"] is not None:
                body["lng"] = float(args["lng"])
            if "note" in args and args["note"]:
                body["observations"] = args["note"]
            
            # Make API call
            headers = self._get_auth_headers(token, request_id)
            headers["Content-Type"] = "application/json"
            response = await self.client.post(
                f"{self.api_base}/resources/attendance/shifts/toggle_clock",
                headers=headers,
                json=body
            )
            if response.status_code >= 400:
                error_data = response.json() if response.content else {}
                raise Exception(f"Factorial API error {response.status_code}: {error_data}")
            data = response.json() if response.content else {}
            
            # Compose friendly message
            action = data.get("action") or ("clock_in_time" in data and "clock in") or ("clock_out_time" in data and "clock out")
            if "clock_in_time" in data:
                message = f"✅ Clocked in at {data['clock_in_time']} (location: {location_type.replace('_',' ')})"
            elif "clock_out_time" in data:
                message = f"✅ Clocked out at {data['clock_out_time']} (location: {location_type.replace('_',' ')})"
            else:
                message = "✅ Attendance updated successfully"
            
            return {"success": True, "message": message, "data": data}
        except Exception as e:
            raise Exception(f"Toggle clock failed: {str(e)}")
    
    async def _execute_get_shift_status(self, args: Dict[str, Any], token: str, request_id: str) -> Dict[str, Any]:
        """Execute get today's shift status"""
        try:
            response = await self.client.get(
                f"{self.api_base}/resources/attendance/shifts/current",
                headers=self._get_auth_headers(token, request_id)
            )
            
            if response.status_code >= 400:
                error_data = response.json() if response.content else {}
                raise Exception(f"Factorial API error {response.status_code}: {error_data}")
            
            data = response.json() if response.content else {}
            
            # Format status message
            status = data.get("status", "unknown")
            message = f"📍 Today's status: {status}"
            
            if "clock_in_time" in data:
                message += f" (Clocked in at {data['clock_in_time']})"
            if "clock_out_time" in data:
                message += f" (Clocked out at {data['clock_out_time']})"
            
            return {
                "success": True,
                "message": message,
                "data": data
            }
            
        except Exception as e:
            raise Exception(f"Get shift status failed: {str(e)}")
    
    async def _execute_whois(self, args: Dict[str, Any], token: str, request_id: str) -> Dict[str, Any]:
        """Execute employee search"""
        try:
            query = args.get("query", "").strip()
            if not query:
                raise ValueError("Search query is required")
            
            # Prefer Factorial API parameters: use emails[] if it looks like an email,
            # otherwise use full_text_name for broader name search
            params: Dict[str, Any] = {
                "only_active": False,
                "only_managers": False
            }
            if "@" in query:
                params["emails[]"] = [query]
            else:
                params["full_text_name"] = query
            
            response = await self.client.get(
                f"{self.api_base}/resources/employees/employees",
                headers=self._get_auth_headers(token, request_id),
                params=params
            )
            
            if response.status_code >= 400:
                error_data = response.json() if response.content else {}
                raise Exception(f"Factorial API error {response.status_code}: {error_data}")
            
            data = response.json() if response.content else {}
            # Factorial API wraps response in {"data": [...], "meta": {...}}
            employees = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            
            if not employees:
                return {
                    "success": True,
                    "message": f"❓ No employee found for '{query}'",
                    "data": []
                }
            
            # Format first employee found
            emp = employees[0]
            message = f"👤 {emp.get('full_name', 'Unknown')}"
            
            if emp.get('position'):
                message += f" — {emp['position']}"
            if emp.get('email'):
                message += f", {emp['email']}"
            
            return {
                "success": True,
                "message": message,
                "data": emp
            }
            
        except Exception as e:
            raise Exception(f"Employee search failed: {str(e)}")
    
    async def _execute_list_employees(self, args: Dict[str, Any], token: str, request_id: str) -> Dict[str, Any]:
        """Execute list employees with support for Factorial API parameters"""
        try:
            # Parse limit
            limit = int(args.get("limit", 20)) if args.get("limit") else 20
            params = {"limit": min(limit, 100)}  # Cap at 100
            
            # Add array parameters (ids, access_ids, emails, etc.)
            ids = self._to_int_list(args.get("ids"))
            if ids: params["ids[]"] = ids
            access_ids = self._to_int_list(args.get("access_ids"))
            if access_ids: params["access_ids[]"] = access_ids
            emails = self._to_str_list(args.get("emails"))
            if emails: params["emails[]"] = emails
            legal_entity_ids = self._to_int_list(args.get("legal_entity_ids"))
            if legal_entity_ids: params["legal_entity_ids[]"] = legal_entity_ids
            team_ids = self._to_int_list(args.get("team_ids"))
            if team_ids: params["team_ids[]"] = team_ids
            location_ids = self._to_int_list(args.get("location_ids"))
            if location_ids: params["location_ids[]"] = location_ids
            
            # Add string parameters
            if args.get("full_text_name"):
                params["full_text_name"] = args["full_text_name"].strip()
            
            if args.get("name_starts_with"):
                params["name_starts_with"] = args["name_starts_with"].strip()
            
            # Add boolean parameters (only_active and only_managers are required by API)
            params["only_active"] = self._to_bool(args.get("only_active", False))
            params["only_managers"] = self._to_bool(args.get("only_managers", False))
            
            # Backward compatibility: support old "search" parameter
            if args.get("search") and not args.get("full_text_name"):
                params["full_text_name"] = args["search"].strip()
            
            response = await self.client.get(
                f"{self.api_base}/resources/employees/employees",
                headers=self._get_auth_headers(token, request_id),
                params=params
            )
            
            if response.status_code >= 400:
                error_data = response.json() if response.content else {}
                raise Exception(f"Factorial API error {response.status_code}: {error_data}")
            
            data = response.json() if response.content else {}
            # Factorial API wraps response in {"data": [...], "meta": {...}}
            employees = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            
            # Format employee list
            if not employees:
                message = "No employees found"
            else:
                message = f"Found {len(employees)} employee(s):\n"
                for i, emp in enumerate(employees[:10], 1):  # Show first 10
                    message += f"{i}. {emp.get('full_name', 'Unknown')}"
                    if emp.get('position'):
                        message += f" ({emp['position']})"
                    message += "\n"
                
                if len(employees) > 10:
                    message += f"... and {len(employees) - 10} more"
            
            return {
                "success": True,
                "message": message,
                "data": employees
            }
            
        except Exception as e:
            raise Exception(f"List employees failed: {str(e)}")
    
    async def _execute_get_employee_details(self, args: Dict[str, Any], token: str, request_id: str) -> Dict[str, Any]:
        """Execute get employee details with auto-resolution by name/email"""
        try:
            # Accept multiple ways to identify an employee
            employee_id = str(args.get("employee_id", "")).strip()
            search_query = (args.get("search") or args.get("name") or args.get("email") or "").strip()
            
            # Preflight validation: ensure we have a valid numeric ID
            if employee_id and not employee_id.isdigit():
                # If employee_id looks like a name/email, treat it as search
                if not search_query and employee_id:
                    search_query = employee_id
                    employee_id = ""
            
            # If no valid employee_id, try to resolve via search
            if not employee_id or not employee_id.isdigit():
                if not search_query:
                    return {
                        "success": False,
                        "message": "Please provide either an employee ID or a name/email to search for.",
                        "needs": {"field": "employee_id", "type": "integer", "or": "search"}
                    }
                
                # Search for the employee using Factorial API parameters
                search_params = {
                    "full_text_name": search_query,
                    "limit": 10,
                    "only_active": False,
                    "only_managers": False
                }
                
                # If search looks like an email, use emails parameter instead
                if "@" in search_query:
                    search_params["emails[]"] = [search_query]
                    del search_params["full_text_name"]
                
                search_response = await self.client.get(
                    f"{self.api_base}/resources/employees/employees",
                    headers=self._get_auth_headers(token, request_id),
                    params=search_params
                )
                
                if search_response.status_code >= 400:
                    error_data = search_response.json() if search_response.content else {}
                    raise Exception(f"Employee search failed: {error_data}")
                
                search_data = search_response.json() if search_response.content else {}
                all_matches = search_data.get("data", []) if isinstance(search_data, dict) else []
                
                # Filter matches more strictly if the API didn't
                search_lower = search_query.lower()
                matches = []
                for emp in all_matches:
                    full_name = emp.get("full_name", "").lower()
                    email = emp.get("email", "").lower()
                    # Check if search query matches full name or email
                    if (search_lower in full_name or 
                        full_name == search_lower or
                        search_lower in email or
                        email == search_lower):
                        matches.append(emp)
                
                # If no strict matches, use all results
                if not matches and all_matches:
                    matches = all_matches
                
                if not matches:
                    return {
                        "success": False,
                        "message": f"No employee found matching '{search_query}'.",
                        "data": []
                    }
                
                # Check for exact full name match
                exact_matches = [emp for emp in matches if emp.get("full_name", "").lower() == search_lower]
                if len(exact_matches) == 1:
                    # Perfect match - use it
                    employee_id = str(exact_matches[0].get("id", ""))
                elif len(matches) == 1:
                    # Single match - use it
                    employee_id = str(matches[0].get("id", ""))
                else:
                    # Multiple matches - need clarification
                    choices = []
                    for emp in matches[:5]:  # Limit to 5 for clarity
                        choices.append({
                            "id": emp.get("id"),
                            "full_name": emp.get("full_name", "Unknown"),
                            "email": emp.get("email", ""),
                            "position": emp.get("position", "")
                        })
                    
                    return {
                        "success": False,
                        "message": f"Found {len(matches)} employees matching '{search_query}'. Please specify which one:",
                        "data": choices,
                        "needs": {"field": "employee_id", "type": "integer"}
                    }
            
            # Now fetch the employee details with validated ID
            response = await self.client.get(
                f"{self.api_base}/resources/employees/employees/{employee_id}",
                headers=self._get_auth_headers(token, request_id)
            )
            
            if response.status_code >= 400:
                error_data = response.json() if response.content else {}
                raise Exception(f"Factorial API error {response.status_code}: {error_data}")
            
            response_data = response.json() if response.content else {}
            # Factorial API might wrap in {"data": {...}}
            data = response_data.get("data", response_data) if isinstance(response_data, dict) and "data" in response_data else response_data
            
            # Format employee details
            message = f"👤 {data.get('full_name', 'Unknown')}"
            if data.get('position'):
                message += f"\n📋 Position: {data['position']}"
            if data.get('email'):
                message += f"\n📧 Email: {data['email']}"
            if data.get('phone'):
                message += f"\n📞 Phone: {data['phone']}"
            if data.get('department'):
                message += f"\n🏢 Department: {data['department']}"
            if data.get('location'):
                message += f"\n📍 Location: {data['location']}"
            if data.get('manager'):
                message += f"\n👔 Manager: {data['manager']}"
            
            return {
                "success": True,
                "message": message,
                "data": data
            }
            
        except Exception as e:
            raise Exception(f"Get employee details failed: {str(e)}")
    
    async def _execute_get_attendance_history(self, args: Dict[str, Any], token: str, request_id: str) -> Dict[str, Any]:
        """Execute get attendance history"""
        try:
            start_date = args.get("start_date", "").strip()
            end_date = args.get("end_date", "").strip()
            
            if not start_date or not end_date:
                raise ValueError("Both start_date and end_date are required")
            
            response = await self.client.get(
                f"{self.api_base}/resources/attendance/shifts",
                headers=self._get_auth_headers(token, request_id),
                params={
                    "start_date": start_date,
                    "end_date": end_date
                }
            )
            
            if response.status_code >= 400:
                error_data = response.json() if response.content else {}
                raise Exception(f"Factorial API error {response.status_code}: {error_data}")
            
            data = response.json() if response.content else {}
            # Factorial API wraps response in {"data": [...], "meta": {...}}
            shifts = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            
            # Format attendance history
            if not shifts:
                message = f"No attendance records found for {start_date} to {end_date}"
            else:
                message = f"📊 Attendance history ({start_date} to {end_date}):\n"
                for shift in shifts[:10]:  # Show first 10
                    clock_in = shift.get('clock_in_time', 'N/A')
                    clock_out = shift.get('clock_out_time', 'N/A')
                    message += f"• {shift.get('date', 'N/A')}: {clock_in} - {clock_out}\n"
                
                if len(shifts) > 10:
                    message += f"... and {len(shifts) - 10} more records"
            
            return {
                "success": True,
                "message": message,
                "data": shifts
            }
            
        except Exception as e:
            raise Exception(f"Get attendance history failed: {str(e)}")
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
