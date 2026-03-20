-- name: is-user-following-for-another^
SELECT CASE
           WHEN following_id IS NULL THEN
               FALSE
           ELSE
               TRUE
           END AS is_following
FROM users u
         LEFT OUTER JOIN followers_to_followings f ON u.id = f.follower_id
    AND f.following_id = (
        SELECT id
        FROM users
        WHERE username = :following_username)
WHERE u.username = :follower_username
LIMIT 1;

-- name: get-users-by-usernames
SELECT id, username, email, bio, image, created_at, updated_at
FROM users
WHERE username = ANY(:usernames);

-- name: get-following-status-for-usernames
SELECT 
    u.username as following_username,
    CASE WHEN f.follower_id IS NOT NULL THEN TRUE ELSE FALSE END as is_following
FROM users u
LEFT OUTER JOIN followers_to_followings f 
    ON u.id = f.following_id 
    AND f.follower_id = (SELECT id FROM users WHERE username = :follower_username)
WHERE u.username = ANY(:following_usernames);


-- name: subscribe-user-to-another!
INSERT INTO followers_to_followings (follower_id, following_id)
VALUES ((
            SELECT id
            FROM users
            WHERE username = :follower_username), (
            SELECT id
            FROM users
            WHERE username = :following_username));

-- name: unsubscribe-user-from-another!
DELETE
FROM followers_to_followings
WHERE follower_id = (
    SELECT id
    FROM users
    WHERE username = :follower_username)
  AND following_id = (
    SELECT id
    FROM users
    WHERE username = :following_username);
