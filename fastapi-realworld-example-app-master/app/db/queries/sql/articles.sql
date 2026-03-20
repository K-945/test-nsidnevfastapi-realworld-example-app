-- name: add-article-to-favorites!
INSERT INTO favorites (user_id, article_id)
VALUES ((SELECT id FROM users WHERE username = :username),
        (SELECT id FROM articles WHERE slug = :slug))
ON CONFLICT DO NOTHING;


-- name: remove-article-from-favorites!
DELETE
FROM favorites
WHERE user_id = (SELECT id FROM users WHERE username = :username)
  AND article_id = (SELECT id FROM articles WHERE slug = :slug);


-- name: is-article-in-favorites^
SELECT CASE WHEN count(user_id) > 0 THEN TRUE ELSE FALSE END AS favorited
FROM favorites
WHERE user_id = (SELECT id FROM users WHERE username = :username)
  AND article_id = (SELECT id FROM articles WHERE slug = :slug);


-- name: get-favorites-count-for-article^
SELECT count(*) as favorites_count
FROM favorites
WHERE article_id = (SELECT id FROM articles WHERE slug = :slug);


-- name: get-tags-for-article-by-slug
SELECT t.tag
FROM tags t
         INNER JOIN articles_to_tags att ON
        t.tag = att.tag
        AND
        att.article_id = (SELECT id FROM articles WHERE slug = :slug);


-- name: get-article-by-slug^
SELECT id,
       slug,
       title,
       description,
       body,
       created_at,
       updated_at,
       (SELECT username FROM users WHERE id = author_id) AS author_username
FROM articles
WHERE slug = :slug
LIMIT 1;


-- name: create-new-article<!
WITH author_subquery AS (
    SELECT id, username
    FROM users
    WHERE username = :author_username
)
INSERT
INTO articles (slug, title, description, body, author_id)
VALUES (:slug, :title, :description, :body, (SELECT id FROM author_subquery))
RETURNING
    id,
    slug,
    title,
    description,
    body,
        (SELECT username FROM author_subquery) as author_username,
    created_at,
    updated_at;


-- name: add-tags-to-article*!
INSERT INTO articles_to_tags (article_id, tag)
VALUES ((SELECT id FROM articles WHERE slug = :slug),
        (SELECT tag FROM tags WHERE tag = :tag))
ON CONFLICT DO NOTHING;


-- name: update-article<!
UPDATE articles
SET slug        = :new_slug,
    title       = :new_title,
    body        = :new_body,
    description = :new_description
WHERE slug = :slug
  AND author_id = (SELECT id FROM users WHERE username = :author_username)
RETURNING updated_at;


-- name: delete-article!
DELETE
FROM articles
WHERE slug = :slug
  AND author_id = (SELECT id FROM users WHERE username = :author_username);


-- name: get-articles-for-feed
SELECT a.id,
       a.slug,
       a.title,
       a.description,
       a.body,
       a.created_at,
       a.updated_at,
       (
           SELECT username
           FROM users
           WHERE id = a.author_id
       ) AS author_username
FROM articles a
         INNER JOIN followers_to_followings f ON
        f.following_id = a.author_id AND
        f.follower_id = (SELECT id FROM users WHERE username = :follower_username)
ORDER BY a.created_at
LIMIT :limit
OFFSET
:offset;

-- name: get-article-by-slug-with-author-and-stats^
SELECT a.id,
       a.slug,
       a.title,
       a.description,
       a.body,
       a.created_at,
       a.updated_at,
       u.username AS author_username,
       u.bio AS author_bio,
       u.image AS author_image,
       COALESCE(fav.favorites_count, 0) AS favorites_count,
       ARRAY(
           SELECT t.tag
           FROM tags t
           INNER JOIN articles_to_tags att ON t.tag = att.tag
           WHERE att.article_id = a.id
       ) AS tag_list
FROM articles a
INNER JOIN users u ON a.author_id = u.id
LEFT JOIN (
    SELECT article_id, COUNT(*) AS favorites_count
    FROM favorites
    GROUP BY article_id
) fav ON a.id = fav.article_id
WHERE a.slug = :slug
LIMIT 1;

-- name: get-article-by-slug-with-user-stats^
WITH article_base AS (
    SELECT a.id,
           a.slug,
           a.title,
           a.description,
           a.body,
           a.created_at,
           a.updated_at,
           u.username AS author_username,
           u.bio AS author_bio,
           u.image AS author_image,
           COALESCE(fav.favorites_count, 0) AS favorites_count,
           ARRAY(
               SELECT t.tag
               FROM tags t
               INNER JOIN articles_to_tags att ON t.tag = att.tag
               WHERE att.article_id = a.id
           ) AS tag_list
    FROM articles a
    INNER JOIN users u ON a.author_id = u.id
    LEFT JOIN (
        SELECT article_id, COUNT(*) AS favorites_count
        FROM favorites
        GROUP BY article_id
    ) fav ON a.id = fav.article_id
    WHERE a.slug = :slug
    LIMIT 1
)
SELECT ab.*,
       CASE WHEN f.following_id IS NOT NULL THEN TRUE ELSE FALSE END AS author_following,
       CASE WHEN uf.article_id IS NOT NULL THEN TRUE ELSE FALSE END AS user_favorited
FROM article_base ab
LEFT JOIN followers_to_followings f ON 
    f.follower_id = (SELECT id FROM users WHERE username = :requested_username) AND
    f.following_id = (SELECT id FROM users WHERE username = ab.author_username)
LEFT JOIN favorites uf ON
    uf.user_id = (SELECT id FROM users WHERE username = :requested_username) AND
    uf.article_id = ab.id;

-- name: filter-articles-with-stats
WITH filtered_articles AS (
    SELECT DISTINCT a.id,
           a.slug,
           a.title,
           a.description,
           a.body,
           a.created_at,
           a.updated_at,
           u.username AS author_username,
           u.bio AS author_bio,
           u.image AS author_image
    FROM articles a
    INNER JOIN users u ON a.author_id = u.id
    WHERE 1=1
    {{filter_conditions}}
    ORDER BY a.created_at
    LIMIT :limit
    OFFSET :offset
)
SELECT fa.*,
       COALESCE(fav.favorites_count, 0) AS favorites_count,
       ARRAY(
           SELECT t.tag
           FROM tags t
           INNER JOIN articles_to_tags att ON t.tag = att.tag
           WHERE att.article_id = fa.id
       ) AS tag_list
FROM filtered_articles fa
LEFT JOIN (
    SELECT article_id, COUNT(*) AS favorites_count
    FROM favorites
    GROUP BY article_id
) fav ON fa.id = fav.article_id
ORDER BY fa.created_at DESC;

-- name: filter-articles-with-stats-and-user^
WITH filtered_articles AS (
    SELECT DISTINCT a.id,
           a.slug,
           a.title,
           a.description,
           a.body,
           a.created_at,
           a.updated_at,
           u.username AS author_username,
           u.bio AS author_bio,
           u.image AS author_image
    FROM articles a
    INNER JOIN users u ON a.author_id = u.id
    WHERE 1=1
    {{filter_conditions}}
    ORDER BY a.created_at
    LIMIT :limit
    OFFSET :offset
)
SELECT fa.*,
       COALESCE(fav.favorites_count, 0) AS favorites_count,
       ARRAY(
           SELECT t.tag
           FROM tags t
           INNER JOIN articles_to_tags att ON t.tag = att.tag
           WHERE att.article_id = fa.id
       ) AS tag_list,
       CASE WHEN f.following_id IS NOT NULL THEN TRUE ELSE FALSE END AS author_following,
       CASE WHEN uf.article_id IS NOT NULL THEN TRUE ELSE FALSE END AS user_favorited
FROM filtered_articles fa
LEFT JOIN (
    SELECT article_id, COUNT(*) AS favorites_count
    FROM favorites
    GROUP BY article_id
) fav ON fa.id = fav.article_id
LEFT JOIN followers_to_followings f ON 
    f.follower_id = (SELECT id FROM users WHERE username = :requested_username) AND
    f.following_id = (SELECT id FROM users WHERE username = fa.author_username)
LEFT JOIN favorites uf ON
    uf.user_id = (SELECT id FROM users WHERE username = :requested_username) AND
    uf.article_id = fa.id
ORDER BY fa.created_at DESC;

-- name: get-articles-for-feed-with-stats
WITH feed_articles AS (
    SELECT a.id,
           a.slug,
           a.title,
           a.description,
           a.body,
           a.created_at,
           a.updated_at,
           u.username AS author_username,
           u.bio AS author_bio,
           u.image AS author_image
    FROM articles a
    INNER JOIN users u ON a.author_id = u.id
    INNER JOIN followers_to_followings f ON
        f.following_id = a.author_id AND
        f.follower_id = (SELECT id FROM users WHERE username = :follower_username)
    ORDER BY a.created_at
    LIMIT :limit
    OFFSET :offset
)
SELECT fa.*,
       COALESCE(fav.favorites_count, 0) AS favorites_count,
       ARRAY(
           SELECT t.tag
           FROM tags t
           INNER JOIN articles_to_tags att ON t.tag = att.tag
           WHERE att.article_id = fa.id
       ) AS tag_list,
       CASE WHEN f.following_id IS NOT NULL THEN TRUE ELSE FALSE END AS author_following,
       CASE WHEN uf.article_id IS NOT NULL THEN TRUE ELSE FALSE END AS user_favorited
FROM feed_articles fa
LEFT JOIN (
    SELECT article_id, COUNT(*) AS favorites_count
    FROM favorites
    GROUP BY article_id
) fav ON fa.id = fav.article_id
LEFT JOIN followers_to_followings f ON 
    f.follower_id = (SELECT id FROM users WHERE username = :follower_username) AND
    f.following_id = (SELECT id FROM users WHERE username = fa.author_username)
LEFT JOIN favorites uf ON
    uf.user_id = (SELECT id FROM users WHERE username = :follower_username) AND
    uf.article_id = fa.id
ORDER BY fa.created_at DESC;
