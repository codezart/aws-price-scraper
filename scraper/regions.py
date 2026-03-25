"""
Maps the human-readable location strings returned by the AWS Pricing API
to standard AWS region codes (e.g. "US East (N. Virginia)" → "us-east-1").

The Pricing API always uses location strings, never region codes, so this
mapping is required for any region-based filtering or display.

New regions added after this file was written will fall back to returning
the raw location string unchanged.
"""

LOCATION_TO_REGION: dict[str, str] = {
    # North America
    "US East (N. Virginia)": "us-east-1",
    "US East (Ohio)": "us-east-2",
    "US West (N. California)": "us-west-1",
    "US West (Oregon)": "us-west-2",
    "Canada (Central)": "ca-central-1",
    "Canada West (Calgary)": "ca-west-1",
    # South America
    "South America (Sao Paulo)": "sa-east-1",
    # Europe
    "EU (Ireland)": "eu-west-1",
    "EU (London)": "eu-west-2",
    "EU (Paris)": "eu-west-3",
    "EU (Frankfurt)": "eu-central-1",
    "EU (Zurich)": "eu-central-2",
    "EU (Stockholm)": "eu-north-1",
    "EU (Milan)": "eu-south-1",
    "EU (Spain)": "eu-south-2",
    # Asia Pacific
    "Asia Pacific (Tokyo)": "ap-northeast-1",
    "Asia Pacific (Seoul)": "ap-northeast-2",
    "Asia Pacific (Osaka)": "ap-northeast-3",
    "Asia Pacific (Singapore)": "ap-southeast-1",
    "Asia Pacific (Sydney)": "ap-southeast-2",
    "Asia Pacific (Jakarta)": "ap-southeast-3",
    "Asia Pacific (Melbourne)": "ap-southeast-4",
    "Asia Pacific (Bangkok)": "ap-southeast-5",
    "Asia Pacific (Malaysia)": "ap-southeast-5",
    "Asia Pacific (Mumbai)": "ap-south-1",
    "Asia Pacific (Hyderabad)": "ap-south-2",
    "Asia Pacific (Hong Kong)": "ap-east-1",
    # Middle East
    "Middle East (Bahrain)": "me-south-1",
    "Middle East (UAE)": "me-central-1",
    # Africa
    "Africa (Cape Town)": "af-south-1",
    # Israel
    "Israel (Tel Aviv)": "il-central-1",
    # GovCloud
    "AWS GovCloud (US-East)": "us-gov-east-1",
    "AWS GovCloud (US-West)": "us-gov-west-1",
    # China (listed for completeness; the standard Pricing API doesn't cover these)
    "China (Beijing)": "cn-north-1",
    "China (Ningxia)": "cn-northwest-1",
}

# Reverse mapping: region code → location string
REGION_TO_LOCATION: dict[str, str] = {v: k for k, v in LOCATION_TO_REGION.items()}


def location_to_region_code(location: str) -> str:
    """
    Converts a Pricing API location string to an AWS region code.
    Returns the original location string if not found in the mapping
    (handles new regions or special locations like "Any", edge locations).
    """
    return LOCATION_TO_REGION.get(location, location)
