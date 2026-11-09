-- Thay các ID minh họa bằng giá trị từ request hoặc Qdrant.
SELECT * FROM cs406.gallery_index_rows WHERE gallery_id='GALLERY_ID';

SELECT v.item_id,v.asset_id,v.blob_uri,v.sha256,
       g.metadata->'source_occurrences' AS source_occurrences
FROM cs406.gallery_index_rows v
JOIN cs406.gallery_items g USING (gallery_id,item_id,asset_id)
WHERE v.gallery_id='GALLERY_ID' AND v.item_id='ITEM_ID';

SELECT query_id,item_id,relevance FROM cs406.relevance_judgments
WHERE gallery_id='GALLERY_ID' AND query_id='QUERY_ID';
