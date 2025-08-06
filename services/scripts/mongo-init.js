// MongoDB initialization script
db = db.getSiblingDB('subtitles_db');

// Create collections
db.createCollection('bulk_jobs');
db.createCollection('video_tasks');

// Create indexes for better performance
db.bulk_jobs.createIndex({ "job_id": 1 }, { unique: true });
db.bulk_jobs.createIndex({ "status": 1 });
db.bulk_jobs.createIndex({ "created_at": 1 });

db.video_tasks.createIndex({ "task_id": 1 }, { unique: true });
db.video_tasks.createIndex({ "job_id": 1 });
db.video_tasks.createIndex({ "status": 1 });
db.video_tasks.createIndex({ "created_at": 1 });

print('Database initialized successfully');
