import os
from dataclasses import dataclass, field


@dataclass
class ServiceConfig:
    service_code: str
    sheet_name: str
    key_attrs: list[str]
    filters: list[tuple[str, str]] = field(default_factory=list)


_ALL_SERVICES: list[ServiceConfig] = [
    ServiceConfig(
        service_code="AmazonEC2",
        sheet_name="EC2",
        key_attrs=["instanceType", "operatingSystem"],
        filters=[
            ("tenancy", "Shared"),
            ("capacitystatus", "Used"),
            ("preInstalledSw", "NA"),
            ("locationType", "AWS Region"),
        ],
    ),
    ServiceConfig(
        service_code="AmazonRDS",
        sheet_name="RDS",
        key_attrs=["instanceType", "databaseEngine", "deploymentOption"],
        filters=[("locationType", "AWS Region")],
    ),
    ServiceConfig(
        service_code="AmazonS3",
        sheet_name="S3",
        key_attrs=["storageClass", "volumeType"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AWSLambda",
        sheet_name="Lambda",
        key_attrs=["group", "groupDescription"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonEKS",
        sheet_name="EKS",
        key_attrs=["groupDescription"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonElastiCache",
        sheet_name="ElastiCache",
        key_attrs=["instanceType", "cacheEngine"],
        filters=[("locationType", "AWS Region")],
    ),
    ServiceConfig(
        # CloudFront "location" = edge region (e.g. "Europe") — it becomes the
        # pivot column, so it must NOT be a key_attr.
        # Rows = transferType (e.g. "CloudFront to Internet", "HTTP Requests")
        # Columns = edge regions (Europe, United States, Asia Pacific, …)
        service_code="AmazonCloudFront",
        sheet_name="CloudFront",
        key_attrs=["transferType"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonDynamoDB",
        sheet_name="DynamoDB",
        key_attrs=["group", "groupDescription"],
        filters=[],
    ),
    ServiceConfig(
        # "AmazonES" is the legacy code — still correct for OpenSearch Service
        service_code="AmazonES",
        sheet_name="OpenSearch",
        key_attrs=["instanceType", "storageType"],
        filters=[("locationType", "AWS Region")],
    ),
    ServiceConfig(
        service_code="AWSGlue",
        sheet_name="Glue",
        key_attrs=["groupDescription"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonSageMaker",
        sheet_name="SageMaker",
        key_attrs=["instanceType", "component"],
        filters=[("locationType", "AWS Region")],
    ),
    ServiceConfig(
        service_code="AmazonSNS",
        sheet_name="SNS",
        key_attrs=["group", "messageDeliveryProtocol"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonSQS",
        sheet_name="SQS",
        key_attrs=["group", "queueType"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonRedshift",
        sheet_name="Redshift",
        key_attrs=["instanceType", "storageMedia"],
        filters=[("locationType", "AWS Region")],
    ),
    ServiceConfig(
        service_code="AmazonKinesis",
        sheet_name="Kinesis",
        key_attrs=["group", "groupDescription"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonECR",
        sheet_name="ECR",
        key_attrs=["storageClass"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonEFS",
        sheet_name="EFS",
        key_attrs=["storageClass", "throughputClass"],
        filters=[("locationType", "AWS Region")],
    ),
    ServiceConfig(
        service_code="AmazonVPC",
        sheet_name="VPC",
        key_attrs=["group", "groupDescription"],
        filters=[],
    ),
    ServiceConfig(
        # DataTransfer "location" attr = fromLocation = the pivot column (source region).
        # Rows = (toLocation, transferType) so the sheet reads:
        #   "from [region] (column), cost to send to [destination] via [type] (row)"
        service_code="AWSDataTransfer",
        sheet_name="DataTransfer",
        key_attrs=["toLocation", "transferType"],
        filters=[],
    ),
    ServiceConfig(
        service_code="AmazonCloudWatch",
        sheet_name="CloudWatch",
        key_attrs=["group", "groupDescription"],
        filters=[],
    ),
    ServiceConfig(
        # Rows = charge type (Resource-Month, DIR-API-Calls, …)
        # Columns = regions
        service_code="AWSCloudMap",
        sheet_name="CloudMap",
        key_attrs=["type"],
        filters=[("locationType", "AWS Region")],
    ),
]

# Index by service_code for fast lookup
_SERVICE_MAP: dict[str, ServiceConfig] = {s.service_code: s for s in _ALL_SERVICES}


def get_active_services() -> list[ServiceConfig]:
    """
    Returns the list of services to process.
    If the SERVICES env var is set (comma-separated service codes), only those
    are returned. Otherwise all 20 are returned.
    Also applies EC2_LINUX_ONLY env var to add the operatingSystem filter.
    """
    env_services = os.getenv("SERVICES", "").strip()
    if env_services:
        codes = [c.strip() for c in env_services.split(",") if c.strip()]
        services = []
        for code in codes:
            if code in _SERVICE_MAP:
                services.append(_SERVICE_MAP[code])
            else:
                print(f"Warning: unknown service code '{code}', skipping")
        return services

    services = list(_ALL_SERVICES)

    # Apply EC2_LINUX_ONLY filter
    ec2_linux_only = os.getenv("EC2_LINUX_ONLY", "true").lower() == "true"
    if ec2_linux_only:
        for svc in services:
            if svc.service_code == "AmazonEC2":
                if ("operatingSystem", "Linux") not in svc.filters:
                    svc.filters.append(("operatingSystem", "Linux"))
                # operatingSystem is now a constant (always Linux) so drop it
                # from key_attrs — the pivot rows will just be instanceType
                svc.key_attrs = [a for a in svc.key_attrs if a != "operatingSystem"]

    return services
