from typing import Dict, Type, Any
from app.providers.base import BaseProvider
from app.providers.aws_ec2 import AWSEC2Provider
from app.providers.linode import LinodeProvider
from app.providers.gcp import GCPProvider
from app.providers.azure import AzureProvider


class ProviderRegistry:
    _providers: Dict[str, Type[BaseProvider]] = {
        "aws_ec2": AWSEC2Provider,
        "aws_lightsail": AWSEC2Provider,   # Lightsail uses similar boto3 client; dedicated adapter later
        "gcp": GCPProvider,
        "azure": AzureProvider,
        "linode": LinodeProvider,
    }

    @classmethod
    def get_provider(cls, provider_type: str, credentials: Dict[str, Any]) -> BaseProvider:
        klass = cls._providers.get(provider_type)
        if not klass:
            raise ValueError(f"Unknown provider: {provider_type}")
        return klass(credentials)

    @classmethod
    def supported_providers(cls):
        return list(cls._providers.keys())
