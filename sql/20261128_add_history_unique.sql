-- 为 history 表增加 (user_id, news_id) 唯一约束
-- 目的：防止并发请求下同一用户对同一新闻插入多条浏览历史。
--
-- 执行前先检查是否存在重复数据（有结果说明需要先清理，否则 ALTER 会失败）：
--   SELECT user_id, news_id, COUNT(*) AS c
--   FROM history
--   GROUP BY user_id, news_id
--   HAVING c > 1;
--
-- 注意：MySQL 不支持 ADD CONSTRAINT IF NOT EXISTS，重复执行会报
-- “Duplicate key name”，确认约束不存在后再执行即可。

ALTER TABLE history
    ADD CONSTRAINT user_news_unique_history UNIQUE (user_id, news_id);
