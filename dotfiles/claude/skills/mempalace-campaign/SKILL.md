---
name: mempalace-campaign
description: Use when the GM asks to bring up a new campaign mempalace or invokes /mempalace-campaign.
tools: Bash
---

# Bring up a campaign mempalace

Use mneme's managed bringup command with the campaign name and its workspace:

```bash
mneme mp bringup "$campaign" --dir "$campaign_dir"
```

For a requested preview, append `--dry-run`. Report mneme's result, including outstanding steps or a refusal. Mneme owns discovery, configuration, provisioning, the first mine and backup.
