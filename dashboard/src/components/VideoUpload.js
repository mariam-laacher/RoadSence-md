import React, { useState } from 'react';
import axios from 'axios';

function VideoUpload() {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);

  const handleFileChange = (e) => {
    setFile(e.target.files[0]);
  };

  const handleUpload = async () => {
    if (!file) {
      alert('Veuillez sélectionner un fichier');
      return;
    }

    const formData = new FormData();
    formData.append('video', file);

    setUploading(true);
    setUploadStatus(null);

    try {
      const res = await axios.post(
        `${process.env.REACT_APP_API_INGESTION || 'http://localhost:8081'}/video/upload`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        }
      );

      setUploadStatus({
        success: true,
        videoId: res.data.video_id,
        message: res.data.message,
      });
      setFile(null);
    } catch (error) {
      setUploadStatus({
        success: false,
        message: error.response?.data?.error || 'Erreur lors de l\'upload',
      });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="card">
      <h2 className="card-title">Upload de Vidéo</h2>
      <div style={{ maxWidth: '500px' }}>
        <div style={{ marginBottom: '1rem' }}>
          <input
            type="file"
            accept="video/*"
            onChange={handleFileChange}
            style={{ marginBottom: '1rem', width: '100%' }}
          />
        </div>
        <button
          className="btn btn-primary"
          onClick={handleUpload}
          disabled={uploading || !file}
        >
          {uploading ? 'Upload en cours...' : 'Uploader la vidéo'}
        </button>
        {uploadStatus && (
          <div
            style={{
              marginTop: '1rem',
              padding: '1rem',
              borderRadius: '4px',
              backgroundColor: uploadStatus.success ? '#d4edda' : '#f8d7da',
              color: uploadStatus.success ? '#155724' : '#721c24',
            }}
          >
            {uploadStatus.success ? (
              <div>
                <p><strong>Succès!</strong></p>
                <p>Video ID: {uploadStatus.videoId}</p>
                <p>{uploadStatus.message}</p>
              </div>
            ) : (
              <p><strong>Erreur:</strong> {uploadStatus.message}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default VideoUpload;



