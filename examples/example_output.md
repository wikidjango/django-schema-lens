# django-schema-lens — Example Output

This file shows realistic example output for each `schema_lens` subcommand,
generated against a sample Django blog application.

---

## `schema_lens diff`

```
python manage.py schema_lens diff --app blog
```

# Migration Diff

## App: `blog`

**From:** `0001_initial`  →  **To:** `0002_add_published_at`

**Operations:** 3

| Operation          | Model   | Field / Detail                          |
| ------------------ | ------- | --------------------------------------- |
| AddField           | post    | published_at                            |
| AddField           | post    | view_count                              |
| AlterField         | post    | title → CharField (not null)            |

---

## `schema_lens snapshot`

```
python manage.py schema_lens snapshot --app blog
```

# Schema Snapshot

**Apps:** 1  |  **Models:** 2

## App: `blog`

Python module: `myproject.blog`  |  Models: 2

### Post

DB table: `blog_post`

| Field        | Type          | PK  | Null | Blank | Unique | Default  | DB Column    |
| ------------ | ------------- | --- | ---- | ----- | ------ | -------- | ------------ |
| id           | BigAutoField  | Yes | No   | No    | Yes    | —        | id           |
| title        | CharField     | No  | No   | No    | No     | —        | title        |
| body         | TextField     | No  | No   | No    | No     | —        | body         |
| author       | ForeignKey    | No  | No   | No    | No     | —        | author_id    |
| published_at | DateTimeField | No  | Yes  | Yes   | No     | —        | published_at |
| view_count   | IntegerField  | No  | No   | No    | No     | 0        | view_count   |
| created_at   | DateTimeField | No  | No   | No    | No     | now()    | created_at   |

**Unique together:** ('author', 'title')

### Comment

DB table: `blog_comment`

| Field      | Type         | PK  | Null | Blank | Unique | Default | DB Column  |
| ---------- | ------------ | --- | ---- | ----- | ------ | ------- | ---------- |
| id         | BigAutoField | Yes | No   | No    | Yes    | —       | id         |
| post       | ForeignKey   | No  | No   | No    | No     | —       | post_id    |
| author     | ForeignKey   | No  | No   | No    | No     | —       | author_id  |
| body       | TextField    | No  | No   | No    | No     | —       | body       |
| created_at | DateTimeField| No  | No   | No    | No     | now()   | created_at |

---

## `schema_lens models`

```
python manage.py schema_lens models --app blog
```

# Model Summary

**Apps:** 1  |  **Models:** 2

| App  | Model   | DB Table     | Fields | Field Names                                      |
| ---- | ------- | ------------ | ------ | ------------------------------------------------ |
| blog | Post    | blog_post    | 7      | id, title, body, author, published_at, view_count, created_at |
| blog | Comment | blog_comment | 5      | id, post, author, body, created_at               |

---

## `schema_lens audit`

```
python manage.py schema_lens audit --app blog
```

# Breaking Change Audit

**Errors:** 1  |  **Warnings:** 2  |  **Total:** 3

> **1 ERROR(s) found** — these changes may cause data loss or migration failures.

| Severity | App  | Migration               | Operation          | Model   | Field / Detail     | Message                                                                   |
| -------- | ---- | ----------------------- | ------------------ | ------- | ------------------ | ------------------------------------------------------------------------- |
| ERROR    | blog | 0005_remove_body        | RemoveField        | post    | body               | RemoveField 'body' on model 'post' — column will be dropped from the database. |
| WARN     | blog | 0006_rename_slug        | RenameField        | post    | slug → url_slug    | RenameField on model 'post': 'slug' → 'url_slug' — any code referencing the old field name will break. |
| WARN     | blog | 0007_alter_unique       | AlterUniqueTogether| post    | —                  | AlterUniqueTogether on 'post' is removing a unique constraint — duplicate rows may now be inserted. |

---

## `schema_lens history`

```
python manage.py schema_lens history --app blog
```

# Migration History

**Total migrations:** 5

| #    | App  | Migration                    | Operations | Operation Types              | Dependencies              |
| ---- | ---- | ---------------------------- | ---------- | ---------------------------- | ------------------------- |
| 0001 | blog | 0001_initial                 | 2          | CreateModel, CreateModel     | —                         |
| 0002 | blog | 0002_add_published_at        | 2          | AddField, AddField           | blog.0001_initial         |
| 0003 | blog | 0003_alter_title             | 1          | AlterField                   | blog.0002_add_published_at|
| 0004 | blog | 0004_add_index_created_at    | 1          | AddIndex                     | blog.0003_alter_title     |
| 0005 | blog | 0005_remove_body             | 1          | RemoveField                  | blog.0004_add_index_...   |
