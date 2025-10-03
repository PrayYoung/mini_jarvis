# Getting Started with Mini Jarvis

Mini Jarvis connects to Confluence spaces that you approve, indexes them locally, and lets you ask natural language questions.

## Access Control

- Only read-only API tokens or OAuth apps should be used.
- Sensitive labels like `private` or `finance-sensitive` are excluded by default.

## Data Residency

All embeddings are stored in a local Qdrant container. You can keep the volume on encrypted storage to protect content at rest.

## Auditing

Every answered question is registered in the audit log with a timestamp, the caller IP, and the top citations returned to the user.
