import React, { useState } from 'react';
import axios from 'axios';
import { motion, AnimatePresence } from 'framer-motion';
import { ScanLine, Github } from 'lucide-react';
import FileUploader from './components/FileUploader';
import ReceiptDetails from './components/ReceiptDetails';

function App() {
  const [isLoading, setIsLoading] = useState(false);
  const [data, setData] = useState(null);

  const handleFileUpload = async (file) => {
    setIsLoading(true);
    setData(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await axios.post('http://localhost:8000/api/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      // Simulate a small delay for the "processing" effect if it's too fast, 
      // but usually OCR takes time so it's fine.
      setData(response.data);
    } catch (error) {
      console.error("Upload error:", error);
      alert("Failed to process receipt. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen py-12 px-4 sm:px-6 relative overflow-hidden">
      {/* Background blobs */}
      <div className="fixed top-0 left-0 w-full h-full overflow-hidden pointer-events-none -z-10">
        <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] bg-indigo-600/20 blur-[120px] rounded-full mix-blend-screen"></div>
        <div className="absolute bottom-[-10%] right-[-10%] w-[40%] h-[40%] bg-blue-600/20 blur-[120px] rounded-full mix-blend-screen"></div>
        <div className="absolute top-[30%] left-[30%] w-[30%] h-[30%] bg-purple-600/10 blur-[100px] rounded-full mix-blend-screen opacity-50"></div>
      </div>

      {/* Main Content */}
      <div className="max-w-5xl mx-auto">
        <header className="flex flex-col items-center mb-16 text-center">
          <motion.h1
            initial={{ y: 20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.1, duration: 0.5 }}
            className="text-5xl md:text-6xl font-extrabold tracking-tight mb-4"
          >
            <span className="bg-clip-text text-transparent bg-gradient-to-r from-white via-indigo-100 to-blue-200">
              RESSER Quanti
            </span>
          </motion.h1>

          <motion.p
            initial={{ y: 20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.2, duration: 0.5 }}
            className="text-slate-400 text-lg max-w-lg"
          >
            Ajouter votre reçu pour suivre votre quantité de déchet plastique.
          </motion.p>
        </header>

        <main>
          <FileUploader onFileSelect={handleFileUpload} isLoading={isLoading} />

          <div className="mt-12">
            {/* Placeholder for loading state if needed specially, but FileUploader handles visual cue */}
            <ReceiptDetails data={data} />
          </div>
        </main>

        <footer className="mt-24 text-center text-slate-600 text-sm">
          <p className="flex items-center justify-center gap-2">
            <ScanLine className="w-4 h-4" />
            RESSER Quanti Project &copy; 2026
          </p>
        </footer>
      </div>
    </div>
  );
}

export default App;
