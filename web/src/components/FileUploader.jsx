import React, { useCallback, useState } from 'react';
import { Upload, FileType, CheckCircle, AlertCircle } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export default function FileUploader({ onFileSelect, isLoading }) {
    const [dragActive, setDragActive] = useState(false);
    const [error, setError] = useState(null);

    const handleDrag = (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") {
            setDragActive(true);
        } else if (e.type === "dragleave") {
            setDragActive(false);
        }
    };

    const validateFile = (file) => {
        const validTypes = ['application/pdf', 'image/jpeg', 'image/png', 'image/jpg'];
        if (!validTypes.includes(file.type)) {
            setError("Only PDF, JPG, and PNG files are supported.");
            return false;
        }
        setError(null);
        return true;
    };

    const handleDrop = (e) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);

        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            const file = e.dataTransfer.files[0];
            if (validateFile(file)) {
                onFileSelect(file);
            }
        }
    };

    const handleChange = (e) => {
        if (e.target.files && e.target.files[0]) {
            const file = e.target.files[0];
            if (validateFile(file)) {
                onFileSelect(file);
            }
        }
    };

    return (
        <div className="w-full max-w-xl mx-auto mb-8">
            <motion.div
                layout
                className={`relative overflow-hidden rounded-2xl border-2 border-dashed transition-all duration-300 ${dragActive
                    ? "border-blue-500 bg-blue-500/10 shadow-[0_0_30px_rgba(59,130,246,0.3)]"
                    : "border-slate-700 hover:border-slate-500 bg-slate-900/50"
                    } ${isLoading ? "opacity-50 pointer-events-none" : ""}`}
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
            >
                <input
                    type="file"
                    className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10"
                    onChange={handleChange}
                    accept=".pdf,.jpg,.jpeg,.png"
                    disabled={isLoading}
                />

                <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
                    <div className="mb-6 relative">
                        <div className="absolute inset-0 bg-blue-500 blur-2xl opacity-20 rounded-full"></div>
                        <div className="relative bg-slate-800 p-4 rounded-full shadow-xl">
                            <Upload className="w-8 h-8 text-blue-400" />
                        </div>
                    </div>

                    <h3 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-200 to-indigo-200 mb-2">
                        Déposer votre reçu
                    </h3>
                    <p className="text-slate-400 max-w-xs mx-auto mb-6 text-sm">
                        Glissez et déposez votre PDF ou Image ici, ou cliquez pour parcourir.
                    </p>

                    <div className="flex gap-2 text-xs text-slate-500">
                        <span className="bg-slate-800/50 px-2 py-1 rounded border border-slate-700">PDF</span>
                        <span className="bg-slate-800/50 px-2 py-1 rounded border border-slate-700">JPG</span>
                        <span className="bg-slate-800/50 px-2 py-1 rounded border border-slate-700">PNG</span>
                    </div>
                </div>

                {/* Scan line animation when loading */}
                {isLoading && (
                    <motion.div
                        initial={{ top: 0 }}
                        animate={{ top: "100%" }}
                        transition={{ repeat: Infinity, duration: 1.5, ease: "linear" }}
                        className="absolute left-0 right-0 h-1 bg-gradient-to-r from-transparent via-blue-500 to-transparent shadow-[0_0_20px_rgba(59,130,246,0.8)] z-0"
                    />
                )}
            </motion.div>

            <AnimatePresence>
                {error && (
                    <motion.div
                        initial={{ opacity: 0, y: -10 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0 }}
                        className="mt-4 p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-red-200 flex items-center gap-3"
                    >
                        <AlertCircle className="w-5 h-5 flex-shrink-0" />
                        <span className="text-sm">{error}</span>
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    );
}
