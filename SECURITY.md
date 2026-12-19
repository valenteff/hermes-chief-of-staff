# Security

This plugin is experimental. Use an isolated, least-privilege profile. Treat the local configuration, aggregate producer, worker, plugin directory and cron scripts as trusted. Keep the SQLite ledger private. A source label does not authenticate a producer.

Model prompts do not enforce access restrictions. Check actual tool permissions, provider data retention and each worker's budget. Disable automatic triage processing unless intended. Pausing a project does not stop previously launched workers. Keep independent operational alarms.

For sensitive findings, use GitHub's private vulnerability reporting option under Security if available. Otherwise open a minimal issue requesting a private channel without revealing details. Do not include credentials, private data or reproduction details in a public issue. Only the latest development branch is maintained at this stage.
