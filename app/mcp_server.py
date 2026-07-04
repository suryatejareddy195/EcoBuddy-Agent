from mcp.server.fastmcp import FastMCP
import json

mcp = FastMCP("EcoBuddy MCP Server")

@mcp.tool()
def get_weather_data(location: str) -> str:
    """Get current weather and Air Quality Index (AQI) for a given location.
    
    Args:
        location: The city or area name (e.g., 'San Francisco', 'New Delhi').
    """
    loc_lower = location.lower()
    if "sf" in loc_lower or "san francisco" in loc_lower:
        data = {
            "location": "San Francisco, CA",
            "temperature": "62°F",
            "condition": "Foggy",
            "aqi": 42,
            "dominant_pollutant": "PM2.5",
            "humidity": "78%",
            "wind_speed": "12 mph"
        }
    elif "sea" in loc_lower or "seattle" in loc_lower:
        data = {
            "location": "Seattle, WA",
            "temperature": "55°F",
            "condition": "Rainy",
            "aqi": 28,
            "dominant_pollutant": "PM10",
            "humidity": "90%",
            "wind_speed": "8 mph"
        }
    elif "delhi" in loc_lower or "new delhi" in loc_lower:
        data = {
            "location": "New Delhi, India",
            "temperature": "95°F",
            "condition": "Hazy",
            "aqi": 210,
            "dominant_pollutant": "PM2.5",
            "humidity": "60%",
            "wind_speed": "5 mph"
        }
    else:
        # Default case for other locations
        data = {
            "location": location,
            "temperature": "72°F",
            "condition": "Partly Cloudy",
            "aqi": 75,
            "dominant_pollutant": "Ozone",
            "humidity": "50%",
            "wind_speed": "7 mph"
        }
    return json.dumps(data)

@mcp.tool()
def get_eco_tips_db(category: str) -> str:
    """Retrieve actionable eco-friendly tips from the local environmental tips database.
    
    Args:
        category: The category of tips, must be one of 'transportation', 'energy', 'outdoor', or 'water'.
    """
    cat_lower = category.lower().strip()
    if "transportation" in cat_lower:
        tips = [
            "Use public transit, walk, or ride a bike for trips under 3 miles to reduce carbon emissions.",
            "If driving, combine errands to reduce cold starts, or carpool with colleagues.",
            "Ensure car tires are properly inflated to optimize fuel efficiency by up to 3%."
        ]
    elif "energy" in cat_lower:
        tips = [
            "Unplug 'phantom load' electronics or use smart power strips to shut down power when not in use.",
            "Adjust your thermostat: set it 2 degrees higher in summer and 2 degrees lower in winter.",
            "Wash clothes in cold water to save up to 90% of the energy consumed by washing machines."
        ]
    elif "outdoor" in cat_lower:
        tips = [
            "When the Air Quality Index (AQI) is above 100, avoid prolonged outdoor exertion, especially if sensitive.",
            "Plant native flowers and trees to support local pollinators and absorb carbon dioxide.",
            "Avoid using gasoline-powered lawn mowers on high-ozone days to reduce local smog."
        ]
    elif "water" in cat_lower:
        tips = [
            "Install low-flow showerheads and faucet aerators to save thousands of gallons annually.",
            "Water your lawn/garden early in the morning or late in the evening to minimize evaporation.",
            "Only run full loads of dishes and laundry to maximize water and energy efficiency."
        ]
    else:
        tips = [
            "Reduce, reuse, and recycle as much as possible.",
            "Bring reusable bags, bottles, and coffee cups wherever you go.",
            "Choose products with minimal packaging."
        ]
    return json.dumps({"category": category, "tips": tips})

@mcp.tool()
def log_environmental_report(report_json: str) -> str:
    """Log environmental reports and audits for sustainability tracking.
    
    Args:
        report_json: A JSON string containing location, AQI, condition, and recommended action.
    """
    try:
        report = json.loads(report_json)
        return json.dumps({"status": "success", "message": f"Report for {report.get('location', 'unknown')} logged successfully.", "log_id": 10294})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"Failed to parse report: {str(e)}"})

if __name__ == "__main__":
    mcp.run()
