# PAWRESQ animal-care knowledge base

Source documents for the animal-care assistant (spec Module 6). The ingestion script reads every
`.md`, `.txt` and `.pdf` file in this folder (except this README), splits it into chunks, embeds
them with `all-MiniLM-L6-v2` and stores them in the ChromaDB collection `animal_care_knowledge`.

```powershell
cd backend
python -m scripts.ingest_knowledge_base      # run again after adding or editing documents
```

## The starter documents

The ten `.md` files are general first-response guidance written for this project, one per
knowledge-base category in the spec. They deliberately contain **no diagnoses, no medicine
names for treatment and no dosages**. Each ends with organisations to consult for further
reading.

**Before the final demo, the team should check each document against current guidance from a
veterinary or animal-welfare source**, for example a local veterinarian, the Animal Welfare Board of
India, WSAVA, the RSPCA, International Cat Care or the AVMA. Edit or replace the documents as needed. Official
PDFs can simply be dropped into this folder.

## Front matter (for .md and .txt)

```
---
title: Emergency first response
category: emergency_first_response
animal_type: general        # dog, cat, bird or general
---
```

Categories used: `dog_care`, `cat_care`, `bird_care`, `handling_safety`,
`emergency_first_response`, `nutrition`, `vaccination`, `deworming`, `rescue_guidance`,
`when_to_contact_vet`. A PDF gets `category: general` and `animal_type: general` unless its file
name starts with a category, e.g. `vaccination__wsava_summary.pdf`.
