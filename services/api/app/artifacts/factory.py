from pathlib import Path

from app.artifacts.filesystem import LocalFilesystemArtifactStorage
from app.artifacts.protocol import ArtifactStorage
from app.artifacts.r2 import R2ArtifactStorage
from app.core.config import AppEnvironment, ArtifactProvider, Settings


def create_artifact_storage(settings: Settings) -> ArtifactStorage:
    if (
        settings.app_env is AppEnvironment.DEVELOPMENT
        and settings.artifact_storage_provider is ArtifactProvider.FILESYSTEM
        and settings.artifact_local_root
    ):
        return LocalFilesystemArtifactStorage(Path(settings.artifact_local_root))
    if settings.artifact_storage_provider is ArtifactProvider.R2:
        if settings.app_env is AppEnvironment.DEVELOPMENT:
            raise RuntimeError("R2 is forbidden for development artifact storage")
        assert settings.r2_account_id
        assert settings.r2_bucket
        assert settings.r2_access_key_id
        assert settings.r2_secret_access_key
        return R2ArtifactStorage(
            account_id=settings.r2_account_id,
            bucket=settings.r2_bucket,
            access_key_id=settings.r2_access_key_id,
            secret_access_key=settings.r2_secret_access_key.get_secret_value(),
        )
    raise RuntimeError("Artifact storage configuration violates the runtime boundary")
