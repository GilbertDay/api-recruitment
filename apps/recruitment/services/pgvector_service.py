from django.db import connections, transaction


def _vec(vector):
    return '[' + ','.join(str(x) for x in vector) + ']'


def upsert_knowledge_base(chunks_with_embeddings, position_id, category, content_id):
    """
    Delete old chunks for content_id then bulk-insert new ones atomically.
    chunks_with_embeddings: list of (text, vector, chunk_index)
    Returns count of inserted chunks.
    CV is NEVER passed here — only knowledge base documents.
    """
    with transaction.atomic(using='recruitment'):
        with connections['recruitment'].cursor() as cursor:
            cursor.execute(
                "DELETE FROM knowledge_base_chunks WHERE content_id = %s::uuid",
                [str(content_id)],
            )
            for text, vector, chunk_index in chunks_with_embeddings:
                cursor.execute(
                    """
                    INSERT INTO knowledge_base_chunks
                        (id, content_id, position_id, category,
                         chunk_index, chunk_text, embedding, created_at)
                    VALUES
                        (gen_random_uuid(), %s::uuid, %s::uuid, %s,
                         %s, %s, %s::vector, NOW())
                    """,
                    [str(content_id), str(position_id), category,
                     chunk_index, text, _vec(vector)],
                )
    return len(chunks_with_embeddings)


def search_knowledge_base(vector, position_id, categories=None, limit=10, score_threshold=0.3):
    """
    Mode 1: semantic search with mandatory position_id filter.
    Optional additional filter on category list.
    Returns list of {"payload": {"text": ..., "position_id": ..., "category": ...}, "score": ...}.
    """
    vec_str = _vec(vector)
    params = [vec_str, str(position_id)]

    category_clause = ""
    if categories:
        category_clause = "AND category = ANY(%s)"
        params.append(categories)

    params += [vec_str, score_threshold, vec_str, limit]

    sql = f"""
        SELECT chunk_text, position_id::text, category,
               1 - (embedding <=> %s::vector) AS similarity
        FROM knowledge_base_chunks
        WHERE position_id = %s::uuid
          {category_clause}
          AND 1 - (embedding <=> %s::vector) >= %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """
    with connections['recruitment'].cursor() as cursor:
        cursor.execute(sql, params)
        rows = cursor.fetchall()

    return [
        {"payload": {"text": row[0], "position_id": row[1], "category": row[2]}, "score": float(row[3])}
        for row in rows
    ]


def search_alternative_positions(vector, limit=50, score_threshold=0.2):
    """
    Mode 2: search across ALL positions (no position_id filter).
    Only category IN ["job_description", "competency"] — excludes requirement & evaluation_criteria.
    Used exclusively for alternative position recommendation (ephemeral vector, never stored).
    Returns list of {"payload": {"text": ..., "position_id": ..., "category": ...}, "score": ...}.
    """
    vec_str = _vec(vector)
    sql = """
        SELECT chunk_text, position_id::text, category,
               1 - (embedding <=> %s::vector) AS similarity
        FROM knowledge_base_chunks
        WHERE category = ANY(%s)
          AND 1 - (embedding <=> %s::vector) >= %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """
    with connections['recruitment'].cursor() as cursor:
        cursor.execute(sql, [
            vec_str,
            ['job_description', 'competency'],
            vec_str, score_threshold,
            vec_str, limit,
        ])
        rows = cursor.fetchall()

    return [
        {"payload": {"text": row[0], "position_id": row[1], "category": row[2]}, "score": float(row[3])}
        for row in rows
    ]
