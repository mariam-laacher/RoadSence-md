package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"time"

	"github.com/gin-gonic/gin"
	_ "github.com/lib/pq"
	"github.com/minio/minio-go/v7"
	"github.com/minio/minio-go/v7/pkg/credentials"
)

type GPSData struct {
	Latitude  float64 `json:"latitude"`
	Longitude float64 `json:"longitude"`
	Timestamp string  `json:"timestamp"`
	Heading   float64 `json:"heading"`
}

type FrameExtraction struct {
	VideoID   string    `json:"video_id"`
	FramePath string    `json:"frame_path"`
	FrameNum  int       `json:"frame_num"`
	GPS       GPSData   `json:"gps"`
	Timestamp time.Time `json:"timestamp"`
}

var minioClient *minio.Client
var db *sql.DB

func initMinIO() {
	endpoint := os.Getenv("MINIO_ENDPOINT")
	accessKey := os.Getenv("MINIO_ACCESS_KEY")
	secretKey := os.Getenv("MINIO_SECRET_KEY")

	client, err := minio.New(endpoint, &minio.Options{
		Creds:  credentials.NewStaticV4(accessKey, secretKey, ""),
		Secure: false,
	})
	if err != nil {
		log.Fatal("Failed to create MinIO client:", err)
	}

	minioClient = client

	ctx := context.Background()
	bucketName := "frames"
	location := "us-east-1"

	err = minioClient.MakeBucket(ctx, bucketName, minio.MakeBucketOptions{Region: location})
	if err != nil {
		exists, errBucketExists := minioClient.BucketExists(ctx, bucketName)
		if errBucketExists == nil && exists {
			log.Printf("Bucket %s already exists", bucketName)
		} else {
			log.Fatal("Failed to create bucket:", err)
		}
	} else {
		log.Printf("Successfully created bucket %s", bucketName)
	}
}

func initDB() {
	host := os.Getenv("POSTGRES_HOST")
	port := 5432
	user := os.Getenv("POSTGRES_USER")
	password := os.Getenv("POSTGRES_PASSWORD")
	dbname := os.Getenv("POSTGRES_DB")

	psqlInfo := fmt.Sprintf("host=%s port=%d user=%s password=%s dbname=%s sslmode=disable",
		host, port, user, password, dbname)

	var err error
	db, err = sql.Open("postgres", psqlInfo)
	if err != nil {
		log.Fatal("Failed to connect to database:", err)
	}

	err = db.Ping()
	if err != nil {
		log.Fatal("Failed to ping database:", err)
	}

	createTable := `
	CREATE TABLE IF NOT EXISTS video_uploads (
		id SERIAL PRIMARY KEY,
		video_id VARCHAR(255) UNIQUE NOT NULL,
		original_filename VARCHAR(255),
		uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
		status VARCHAR(50) DEFAULT 'processing'
	);

	CREATE TABLE IF NOT EXISTS extracted_frames (
		id SERIAL PRIMARY KEY,
		video_id VARCHAR(255) NOT NULL,
		frame_number INTEGER NOT NULL,
		frame_path VARCHAR(500) NOT NULL,
		latitude FLOAT,
		longitude FLOAT,
		heading FLOAT,
		timestamp TIMESTAMP,
		created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
		FOREIGN KEY (video_id) REFERENCES video_uploads(video_id)
	);
	`

	_, err = db.Exec(createTable)
	if err != nil {
		log.Fatal("Failed to create tables:", err)
	}
}

func extractFrames(videoPath string, videoID string, outputDir string) ([]FrameExtraction, error) {
	framesDir := filepath.Join(outputDir, videoID, "frames")
	os.MkdirAll(framesDir, 0755)

	cmd := exec.Command("ffmpeg", "-i", videoPath, "-vf", "fps=1", filepath.Join(framesDir, "frame_%06d.jpg"))
	err := cmd.Run()
	if err != nil {
		return nil, fmt.Errorf("ffprobe failed: %v", err)
	}

	files, err := filepath.Glob(filepath.Join(framesDir, "*.jpg"))
	if err != nil {
		return nil, err
	}

	frames := []FrameExtraction{}
	for i, file := range files {
		frameNum := i + 1
		objectName := fmt.Sprintf("%s/frames/frame_%06d.jpg", videoID, frameNum)

		fileObj, err := os.Open(file)
		if err != nil {
			continue
		}

		stat, err := fileObj.Stat()
		if err != nil {
			fileObj.Close()
			continue
		}

		_, err = minioClient.PutObject(context.Background(), "frames", objectName, fileObj, stat.Size(), minio.PutObjectOptions{})
		fileObj.Close()
		if err != nil {
			log.Printf("Failed to upload frame: %v", err)
			continue
		}

		gps := GPSData{
			Latitude:  0.0,
			Longitude: 0.0,
			Heading:   0.0,
		}

		frame := FrameExtraction{
			VideoID:   videoID,
			FramePath: objectName,
			FrameNum:  frameNum,
			GPS:       gps,
			Timestamp: time.Now(),
		}

		frames = append(frames, frame)

		_, err = db.Exec(`
			INSERT INTO extracted_frames (video_id, frame_number, frame_path, latitude, longitude, heading, timestamp)
			VALUES ($1, $2, $3, $4, $5, $6, $7)
		`, videoID, frameNum, objectName, gps.Latitude, gps.Longitude, gps.Heading, time.Now())
	}

	return frames, nil
}

func uploadVideo(c *gin.Context) {
	file, err := c.FormFile("video")
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "No file uploaded"})
		return
	}

	videoID := fmt.Sprintf("video_%d", time.Now().Unix())
	uploadDir := "/app/uploads"
	os.MkdirAll(uploadDir, 0755)

	filePath := filepath.Join(uploadDir, fmt.Sprintf("%s%s", videoID, filepath.Ext(file.Filename)))
	err = c.SaveUploadedFile(file, filePath)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to save file"})
		return
	}

	_, err = db.Exec("INSERT INTO video_uploads (video_id, original_filename) VALUES ($1, $2)", videoID, file.Filename)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": "Failed to save metadata"})
		return
	}

	go func() {
		frames, err := extractFrames(filePath, videoID, uploadDir)
		if err != nil {
			log.Printf("Frame extraction failed: %v", err)
			db.Exec("UPDATE video_uploads SET status = 'failed' WHERE video_id = $1", videoID)
			return
		}

		db.Exec("UPDATE video_uploads SET status = 'completed' WHERE video_id = $1", videoID)
		log.Printf("Extracted %d frames from video %s", len(frames), videoID)
	}()

	c.JSON(http.StatusOK, gin.H{
		"video_id": videoID,
		"status":   "processing",
		"message":  "Video uploaded and processing started",
	})
}

func getVideoStatus(c *gin.Context) {
	videoID := c.Param("id")

	var status string
	var filename string
	err := db.QueryRow("SELECT status, original_filename FROM video_uploads WHERE video_id = $1", videoID).Scan(&status, &filename)
	if err != nil {
		c.JSON(http.StatusNotFound, gin.H{"error": "Video not found"})
		return
	}

	var frameCount int
	db.QueryRow("SELECT COUNT(*) FROM extracted_frames WHERE video_id = $1", videoID).Scan(&frameCount)

	c.JSON(http.StatusOK, gin.H{
		"video_id":    videoID,
		"status":      status,
		"filename":    filename,
		"frame_count": frameCount,
	})
}

func main() {
	initMinIO()
	initDB()

	r := gin.Default()
	r.POST("/video/upload", uploadVideo)
	r.GET("/video/status/:id", getVideoStatus)
	r.GET("/health", func(c *gin.Context) {
		c.JSON(http.StatusOK, gin.H{"status": "ok"})
	})

	r.Run(":8080")
}

