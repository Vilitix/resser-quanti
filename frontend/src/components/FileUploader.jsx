import React, { useCallback, useState, useEffect } from 'react';
import { Upload, FileType, CheckCircle, AlertCircle } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export default function FileUploader({ onFileSelect, isLoading }) {
    const [dragActive, setDragActive] = useState(false);
    const [error, setError] = useState(null);
    const [previewUrl, setPreviewUrl] = useState(null);

    useEffect(() => {
        return () => {
            if (previewUrl) {
                URL.revokeObjectURL(previewUrl);
            }
        };
    }, [previewUrl]);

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

    const processFile = (file) => {
        if (validateFile(file)) {
            if (file.type.startsWith('image/')) {
                const url = URL.createObjectURL(file);
                setPreviewUrl(url);
            } else {
                setPreviewUrl(null);
            }
            onFileSelect(file);
        }
    };

    const handleDrop = (e) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);

        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            processFile(e.dataTransfer.files[0]);
        }
    };

    const handleChange = (e) => {
        if (e.target.files && e.target.files[0]) {
            processFile(e.target.files[0]);
        }
    };

    return (
        <div className="w-full max-w-2xl mx-auto mb-8">
            <motion.div
                layout
                className={`relative overflow-hidden rounded-3xl border transition-all duration-500 ${dragActive
                    ? "border-zinc-200 bg-white/[0.02]"
                    : "border-zinc-800 bg-zinc-900/20 hover:border-zinc-700"
                    } ${isLoading ? "opacity-40 pointer-events-none" : ""}`}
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

                <div className="flex flex-col items-center justify-center min-h-[300px] text-center">
                    {previewUrl ? (
                        <div className="relative w-full h-full flex flex-col items-center justify-center p-8">
                            <img
                                src={previewUrl}
                                alt="Aperçu"
                                className="max-h-[400px] w-auto object-contain rounded-lg shadow-2xl"
                            />
                        </div>
                    ) : (
                        <div className="py-20 px-6">
                            <div className="mb-8 p-5 rounded-2xl bg-zinc-900 border border-zinc-800 shadow-sm inline-block">
                                <Upload className="w-6 h-6 text-zinc-400" />
                            </div>

                            <h3 className="text-xl font-medium text-white mb-2">
                                {isLoading ? "Traitement en cours..." : "Importer un reçu"}
                            </h3>
                            <p className="text-zinc-500 max-w-xs mx-auto mb-8 text-sm font-light leading-relaxed">
                                Glissez votre document ici ou sélectionnez un fichier depuis votre ordinateur.
                            </p>

                            <div className="flex gap-3 justify-center text-[10px] font-bold text-zinc-600 uppercase tracking-widest">
                                <span className="px-2 py-1 rounded-md border border-zinc-800">PDF</span>
                                <span className="px-2 py-1 rounded-md border border-zinc-800">JPG</span>
                                <span className="px-2 py-1 rounded-md border border-zinc-800">PNG</span>
                            </div>
                        </div>
                    )}
                </div>

                {/* Scan line animation when loading */}
                {isLoading && (
                    <motion.div
                        initial={{ top: 0 }}
                        animate={{ top: "100%" }}
                        transition={{ repeat: Infinity, duration: 2, ease: "linear" }}
                        className="absolute left-0 right-0 h-px bg-white/20 z-0"
                    />
                )}
            </motion.div>

            <AnimatePresence>
                {error && (
                    <motion.div
                        initial={{ opacity: 0, y: -10 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0 }}
                        className="mt-6 p-4 rounded-2xl bg-red-950/20 border border-red-900/30 text-red-400 flex items-center justify-center gap-3"
                    >
                        <AlertCircle className="w-4 h-4 flex-shrink-0" />
                        <span className="text-xs font-medium uppercase tracking-wider">{error}</span>
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    );
}
