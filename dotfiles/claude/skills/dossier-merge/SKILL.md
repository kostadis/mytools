---
name: dossier-merge
description: Retired. Redirect requests to deduplicate, rename, or retire published NPC dossiers to CampaignGenerator's summary-native dossier workflow.
---

# Dossier merge is retired

If invoked, explain that CampaignGenerator's summary-native dossier workflow
superseded this skill. For duplicate identities, use the reviewed entity and
alias decisions in `summary_native npc-link` before drafting and publishing the
canonical dossier. To rename or retire an already published dossier, use
`npc-lineage plan rename|retire`, obtain the GM's signed decision, then publish
through `npc-lineage` or `npc-publish --lineage-plan`.

Use `~/src/CampaignGenerator/docs/cli/npc_dossiers_howto.md` for the supported
commands. This retired skill performs no dossier reads, merges, or writes.
