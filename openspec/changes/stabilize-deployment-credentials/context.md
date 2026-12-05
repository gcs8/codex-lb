A GitOps renderer has no guarantee of access to live Secret data. Supply the same Fernet key on each offline render through protected values, or use the existing Secret or ExternalSecret integration. When adopting this chart for an existing database, preserve the key already used by that database.

Database initialization runs before regular chart resources exist. Its credential Secret must be available before the initialization Job. The database URL used by migrations comes from the same Secret reference as the application.
