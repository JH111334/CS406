-- PostgreSQL cs406 v1.2. Nguồn ../../SchemaDeliverableCS406/implementation/install.sql
\set ON_ERROR_STOP on
BEGIN;
-- 001_schema.sql SHA-256 78ef405d325e3859bb086d101632cceb10dfb859be1bd066fc003970a2f2aa6f
-- DDL chuẩn hiện hành; PDF schema được dựng từ các file SQL này.
CREATE SCHEMA IF NOT EXISTS cs406;
SET LOCAL search_path TO cs406, pg_catalog;

CREATE TABLE dataset_releases (
 gallery_id TEXT PRIMARY KEY,
 dataset_name TEXT NOT NULL, dataset_revision TEXT NOT NULL,
 manifest_uri TEXT NOT NULL, manifest_sha256 CHAR(64) NOT NULL,
 policy JSONB NOT NULL DEFAULT '{}'::jsonb,
 status TEXT NOT NULL CHECK (status IN
  ('draft','frozen','retired')),
 created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE image_assets (
 asset_id TEXT PRIMARY KEY, sha256 CHAR(64) NOT NULL UNIQUE,
 blob_uri TEXT NOT NULL, mime_type TEXT NOT NULL,
 width INT NOT NULL CHECK (width > 0),
 height INT NOT NULL CHECK (height > 0),
 source_uri TEXT, license_info TEXT
);

CREATE TABLE gallery_items (
 item_id TEXT PRIMARY KEY,
 gallery_id TEXT NOT NULL
  REFERENCES dataset_releases(gallery_id),
 asset_id TEXT NOT NULL REFERENCES image_assets(asset_id),
 sample_uid TEXT NOT NULL, relative_path TEXT NOT NULL,
 source_split TEXT NOT NULL CHECK (source_split IN
  ('train','val','test','external')),
 category TEXT,
 is_searchable BOOLEAN NOT NULL DEFAULT true,
 metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
 UNIQUE (gallery_id, sample_uid),
 CONSTRAINT uq_gallery_asset UNIQUE (gallery_id, asset_id),
 UNIQUE (gallery_id, item_id)
);

CREATE TABLE image_descriptions (
 description_id TEXT PRIMARY KEY,
 item_id TEXT NOT NULL REFERENCES gallery_items(item_id),
 text TEXT NOT NULL,
 lang TEXT NOT NULL DEFAULT 'vi',
 source_kind TEXT NOT NULL CHECK (source_kind IN
  ('source_caption','human','generated','dataset_annotation')),
 origin_split TEXT NOT NULL CHECK (origin_split IN
  ('train','val','test','external')),
 is_indexable BOOLEAN NOT NULL DEFAULT false,
 metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE search_queries (
 query_id TEXT PRIMARY KEY,
 gallery_id TEXT NOT NULL
  REFERENCES dataset_releases(gallery_id),
 mode TEXT NOT NULL CHECK (mode IN ('text','image')),
 query_text TEXT,
 query_asset_id TEXT REFERENCES image_assets(asset_id),
 lang TEXT NOT NULL DEFAULT 'vi',
 eval_split TEXT NOT NULL CHECK (eval_split IN
  ('train','dev','test')),
 metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
 UNIQUE (gallery_id, query_id),
 CHECK ((mode='text' AND query_text IS NOT NULL AND
         length(btrim(query_text)) > 0 AND
         query_asset_id IS NULL) OR
        (mode='image' AND query_text IS NULL AND
         query_asset_id IS NOT NULL))
);

CREATE TABLE relevance_judgments (
 gallery_id TEXT NOT NULL,
 query_id TEXT NOT NULL,
 item_id TEXT NOT NULL,
 relevance SMALLINT NOT NULL CHECK (relevance BETWEEN 0 AND 2),
 judge_source TEXT NOT NULL CHECK (judge_source IN
  ('human','imported_gold')),
 notes TEXT,
 PRIMARY KEY (gallery_id, query_id, item_id),
 FOREIGN KEY (gallery_id, query_id)
  REFERENCES search_queries(gallery_id, query_id),
 FOREIGN KEY (gallery_id, item_id)
  REFERENCES gallery_items(gallery_id, item_id)
);

CREATE INDEX ix_gal_asset ON gallery_items(asset_id);

CREATE INDEX ix_gal_release ON gallery_items(gallery_id);

CREATE INDEX ix_desc_item ON image_descriptions(item_id);

CREATE INDEX ix_q_gallery_mode ON search_queries(gallery_id,mode);

CREATE INDEX ix_qrels_item ON relevance_judgments(item_id);
-- 002_constraints_and_views.sql SHA-256 00ce6a792d64f91291aff473562bcb2d4a83eba825a9d96c12fe6061435a25a2
-- Ràng buộc bổ sung giữ nguyên 6 bảng của contract V1.
SET LOCAL search_path TO cs406, pg_catalog;
ALTER TABLE dataset_releases ADD CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$');
ALTER TABLE dataset_releases ADD CHECK (jsonb_typeof(policy)='object');
ALTER TABLE image_assets ADD CHECK (sha256 ~ '^[0-9a-f]{64}$');
ALTER TABLE image_assets ADD CHECK (mime_type LIKE 'image/%');
ALTER TABLE gallery_items ADD CHECK (sample_uid ~ '^[0-9a-f]{64}$');
ALTER TABLE gallery_items ADD CHECK (relative_path<>'' AND
 relative_path=btrim(relative_path) AND relative_path !~ '^/'
 AND relative_path !~ '^[A-Za-z]:'
 AND relative_path !~ '(^|/)\.{1,2}(/|$)'
 AND position(chr(92) IN relative_path)=0
 AND position('//' IN relative_path)=0);
ALTER TABLE gallery_items ADD CHECK (jsonb_typeof(metadata)='object');
ALTER TABLE image_descriptions ADD CHECK (jsonb_typeof(metadata)='object');
ALTER TABLE image_descriptions ADD CHECK (length(btrim(text))>0);
ALTER TABLE search_queries ADD CHECK (jsonb_typeof(metadata)='object');

CREATE VIEW cs406.gallery_index_rows AS
 SELECT g.gallery_id,g.item_id,g.asset_id,g.category,a.blob_uri,a.sha256
 FROM cs406.gallery_items g
 JOIN cs406.image_assets a USING(asset_id)
 JOIN cs406.dataset_releases r USING(gallery_id)
 WHERE g.is_searchable AND r.status='frozen';

-- Caption chỉ vào export này khi được duyệt; không cần cho image-only index.
CREATE VIEW cs406.approved_description_rows AS
 SELECT d.* FROM cs406.image_descriptions d
 JOIN cs406.gallery_items g USING(item_id)
 JOIN cs406.dataset_releases r USING(gallery_id)
 WHERE d.is_indexable AND r.status='frozen'
 AND (d.origin_split IN ('train','external')
      OR r.policy->'allow_eval_descriptions'='true'::jsonb);

CREATE PROCEDURE cs406.assert_integrity()
LANGUAGE plpgsql SET search_path TO cs406,pg_catalog AS $$
BEGIN
 IF EXISTS (SELECT 1 FROM image_descriptions d JOIN gallery_items g USING(item_id)
   JOIN dataset_releases r USING(gallery_id)
   WHERE d.is_indexable AND d.origin_split IN ('val','test')
    AND r.policy->'allow_eval_descriptions' IS DISTINCT FROM 'true'::jsonb)
 THEN RAISE EXCEPTION 'EVAL_DESCRIPTION_NOT_PERMITTED_BY_GALLERY_POLICY'; END IF;
 IF EXISTS (SELECT 1 FROM search_queries q JOIN dataset_releases r USING(gallery_id)
   WHERE r.status='draft')
 THEN RAISE EXCEPTION 'QUERY_GALLERY_NOT_FROZEN'; END IF;
END $$;

ALTER TABLE cs406.dataset_releases ADD CHECK (length(btrim(gallery_id))>0);

ALTER TABLE cs406.image_assets ADD CHECK (length(btrim(asset_id))>0);

ALTER TABLE cs406.gallery_items ADD CHECK (length(btrim(item_id))>0);

ALTER TABLE cs406.image_descriptions ADD CHECK (length(btrim(description_id))>0);

ALTER TABLE cs406.search_queries ADD CHECK (length(btrim(query_id))>0);
-- 004_unique_gallery_asset.sql SHA-256 1fbacba8353ee02445d3d5a890eab105a8c6da2da78cf693bb88a697869c4387
-- v1.1 → v1.2: một ảnh theo bytes trong mỗi gallery; giữ nguyên qrels cũ.
SET LOCAL search_path TO cs406, pg_catalog;
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM gallery_items GROUP BY gallery_id,asset_id HAVING count(*)>1) THEN
  RAISE EXCEPTION 'DUPLICATE_GALLERY_ASSETS_REQUIRE_REVIEW'
   USING HINT='Create a new gallery release with the unique-asset exporter; retain old items and judgments until reviewed.';
 END IF;
 IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='cs406.gallery_items'::regclass
                AND conname='uq_gallery_asset') THEN
  ALTER TABLE gallery_items ADD CONSTRAINT uq_gallery_asset UNIQUE(gallery_id,asset_id);
 END IF;
END $$;
-- 003_validate.sql SHA-256 d3141313179be73c8c1c765ffe4463a618029e39f6ebd3302c4c46022db4efdc
-- Chạy sau mỗi lần ETL và trước đóng băng release.
CALL cs406.assert_integrity();
COMMIT;
