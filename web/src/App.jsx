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
    <div className="min-h-screen py-16 px-4 sm:px-6 bg-zinc-950 text-zinc-100">
      {/* Subtle Grainy Overlay if needed, but keeping it clean for now */}
      <div className="fixed inset-0 pointer-events-none opacity-[0.03] bg-[url('https://grainy-gradients.vercel.app/noise.svg')] brightness-100 contrast-150"></div>

      <div className="max-w-6xl mx-auto relative z-10">
        <header className="flex flex-col items-center mb-20 text-center">
          <motion.div
            initial={{ y: 10, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.6 }}
            className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-zinc-900 border border-zinc-800 text-[10px] font-bold tracking-[0.2em] text-zinc-500 uppercase mb-6"
          >
            <ScanLine className="w-3 h-3" />
            Quantification de Plastique
          </motion.div>

          <motion.h1
            initial={{ y: 10, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.1, duration: 0.6 }}
            className="text-4xl md:text-5xl font-medium tracking-tight mb-4 text-white"
          >
            RESSER Quanti
          </motion.h1>

          <motion.p
            initial={{ y: 10, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.2, duration: 0.6 }}
            className="text-zinc-500 text-sm max-w-sm font-light leading-relaxed"
          >
            Analysez vos tickets de caisse pour mesurer votre impact environnemental.
          </motion.p>
        </header>

        <main className="space-y-24">
          <section>
            <FileUploader onFileSelect={handleFileUpload} isLoading={isLoading} />
          </section>

          <AnimatePresence>
            {data && (
              <motion.section
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5 }}
              >
                <div className="flex items-center gap-4 mb-8">
                  <div className="h-px flex-1 bg-zinc-800"></div>
                  <h2 className="text-[10px] font-bold text-zinc-600 uppercase tracking-[0.3em]">Résultats de l'analyse</h2>
                  <div className="h-px flex-1 bg-zinc-800"></div>
                </div>
                <ReceiptDetails data={data} />
              </motion.section>
            )}
          </AnimatePresence>
        </main>

        <footer className="mt-32 pb-12 text-center text-zinc-700 text-[10px] font-medium tracking-widest uppercase">
          <p className="flex items-center justify-center gap-3">
            <span className="w-1 h-1 rounded-full bg-zinc-800"></span>
            <span>RESSER Project 2026</span>
          </p>
        </footer>
      </div>
    </div>
  );
}

export default App;
