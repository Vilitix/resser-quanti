import React, { useCallback, useState, useEffect, useRef } from 'react';
import { Upload, Camera, FileType, CheckCircle, AlertCircle } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export default function FileUploader({ onFileSelect, isLoading }) {
    const [dragActive, setDragActive] = useState(false);
    const [error, setError] = useState(null);
    const [previewUrl, setPreviewUrl] = useState(null);
    const fileInputRef = useRef(null);
    const cameraInputRef = useRef(null);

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
                    className="hidden"
                    ref={fileInputRef}
                    onChange={handleChange}
                    accept=".pdf,.jpg,.jpeg,.png"
                    disabled={isLoading}
                />
                
                <input
                    type="file"
                    className="hidden"
                    ref={cameraInputRef}
                    onChange={handleChange}
                    accept="image/*"
                    capture="environment"
                    disabled={isLoading}
                />

                <div className="flex flex-col items-center justify-center min-h-[300px] text-center p-6 w-full">
                    {previewUrl ? (
                        <div className="relative w-full h-full flex flex-col items-center justify-center p-2 group">
                            <img
                                src={previewUrl}
                                alt="Aperçu"
                                className={`max-h-[400px] w-auto object-contain rounded-lg shadow-2xl transition-opacity duration-300 ${!isLoading ? 'group-hover:opacity-40' : ''}`}
                            />
                            {!isLoading && (
                                <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                                    <div className="flex gap-4">
                                        <button
                                            type="button"
                                            onClick={(e) => { e.stopPropagation(); fileInputRef.current.click(); }}
                                            className="p-4 rounded-xl bg-zinc-900 border border-zinc-700 text-white hover:bg-zinc-800 shadow-xl flex items-center justify-center flex-col gap-2"
                                        >
                                            <Upload className="w-6 h-6" />
                                            <span className="text-xs font-semibold">Fichier</span>
                                        </button>
                                        <button
                                            type="button"
                                            onClick={(e) => { e.stopPropagation(); cameraInputRef.current.click(); }}
                                            className="p-4 rounded-xl bg-zinc-900 border border-zinc-700 text-white hover:bg-zinc-800 shadow-xl flex items-center justify-center flex-col gap-2"
                                        >
                                            <Camera className="w-6 h-6" />
                                            <span className="text-xs font-semibold">Caméra</span>
                                        </button>
                                    </div>
                                </div>
                            )}
                        </div>
                    ) : (
                        <div className="py-12 px-6 flex flex-col items-center w-full">
                            <div className="mb-8 flex gap-4 w-full justify-center">
                                <button
                                    type="button"
                                    onClick={() => fileInputRef.current.click()}
                                    className="p-6 rounded-2xl bg-zinc-900/80 border border-zinc-800 shadow-sm hover:bg-zinc-800 hover:border-zinc-700 hover:scale-105 transition-all flex flex-col items-center gap-3 w-40"
                                >
                                    <Upload className="w-8 h-8 text-zinc-400" />
                                    <span className="text-sm font-medium text-zinc-300">Mon fichier</span>
                                </button>
                                
                                <button
                                    type="button"
                                    onClick={() => cameraInputRef.current.click()}
                                    className="p-6 rounded-2xl bg-zinc-900/80 border border-zinc-800 shadow-sm hover:bg-zinc-800 hover:border-zinc-700 hover:scale-105 transition-all flex flex-col items-center gap-3 w-40"
                                >
                                    <Camera className="w-8 h-8 text-zinc-400" />
                                    <span className="text-sm font-medium text-zinc-300">Prendre photo</span>
                                </button>
                            </div>

                            <h3 className="text-xl font-medium text-white mb-2">
                                {isLoading ? "Traitement en cours..." : "Soumettre un reçu"}
                            </h3>
                            <p className="text-zinc-500 max-w-xs mx-auto mb-8 text-sm font-light leading-relaxed">
                                Glissez votre document ici, importez un fichier ou prenez une photo.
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
