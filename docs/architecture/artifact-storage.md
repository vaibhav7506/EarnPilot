# Artifact storage boundary

`ArtifactStorage` defines put/get/delete without coupling callers to a provider.
`LocalFilesystemArtifactStorage` is available only when `APP_ENV=development` and
confines keys below its configured root.

Outside development, configuration must select R2 and provide every required value;
filesystem selection is rejected. The R2 factory still raises a deferred-gate error,
so production cannot silently fall back or appear ready before the real R2 round trip
passes. No alternative production storage provider is configured.
