import React, { useState } from 'react';
/* import axios from 'axios'; */
/* keeping unused axios commented in case user wants it back or I should just remove it if it was unused. The original code had it but didn't use it in the snippet I saw? Wait, let's check. Line 2 was import axios. But the code used fetch. I will keep it. */
import axios from 'axios';
import { motion, AnimatePresence } from 'framer-motion';
import { ScanLine, Scale } from 'lucide-react';
import { Link } from 'react-router-dom';
import FileUploader from '../components/FileUploader';
import ReceiptDetails from '../components/ReceiptDetails';

function Home() {
    const [isLoading, setIsLoading] = useState(false);
    const [data, setData] = useState(null);
    const [logs, setLogs] = useState([]);

    const totalPlastic = data?.items?.reduce((acc, item) => {
        const weight = (item.estimated_plastic_weight != null && item.estimated_plastic_weight > 0)
            ? item.estimated_plastic_weight
            : (item.plastic_info?.total_plastic_weight || 0);
        return acc + weight;
    }, 0) || 0;

    const handleFileUpload = async (file) => {
        setIsLoading(true);
        setData(null);
        setLogs([]);

        const formData = new FormData();
        formData.append('file', file);

        try {
            const apiUrl = `/api/upload`;
            const response = await fetch(apiUrl, {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n');

                // Process all complete lines
                buffer = lines.pop(); // Keep the incomplete line in the buffer

                for (const line of lines) {
                    if (!line.trim()) continue;
                    try {
                        const event = JSON.parse(line);
                        if (event.type === 'log') {
                            setLogs(prev => [...prev, { message: event.message, timestamp: new Date() }]);
                        } else if (event.type === 'result') {
                            setData(event.data);
                        } else if (event.type === 'error') {
                            console.error("Backend error:", event.message);
                            alert(`Erreur: ${event.message}`);
                        }
                    } catch (e) {
                        console.error("Error parsing stream line:", e);
                    }
                }
            }

        } catch (error) {
            console.error("Upload error:", error);
            alert("Erreur lors du traitement du ticket.");
        } finally {
            setIsLoading(false);
        }
    };

    const triggerDebugMode = () => {
        setIsLoading(false);
        setData({
            chain: "SUPERMARCHÉ MATCH (DEBUG)",
            items: [
                {
                    ocr_name: "EAU MINERAL NON RECONNU",
                    db_name: null, // failed to match with database
                    code: null,
                    source: "fuzzy",
                    plastic_info: null,
                    is_bulk: false
                },
                {
                    ocr_name: "POMMES VRAC",
                    db_name: null,
                    code: null,
                    source: "fuzzy",
                    plastic_info: null,
                    is_bulk: true
                }
            ]
        });
        setLogs([{ message: "[DEBUG] Dummie data loaded", timestamp: new Date() }]);
    };

    return (
        <div className="min-h-screen py-16 px-4 sm:px-6 bg-zinc-950 text-zinc-100">
            {/* Subtle Grainy Overlay */}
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
                        <div className="flex justify-center mt-4">
                            <button 
                                onClick={triggerDebugMode}
                                className="px-4 py-2 bg-yellow-500/10 hover:bg-yellow-500/20 text-yellow-500 text-[10px] font-bold tracking-widest uppercase rounded-lg border border-yellow-500/20 transition-all"
                            >
                                ⚡ Mode Debug (Test UI)
                            </button>
                        </div>
                        {/* Logs Display */}
                        {logs.length > 0 && !data && (
                            <div className="mt-8 max-w-xl mx-auto font-mono text-xs text-zinc-500 space-y-1 bg-zinc-900/50 p-4 rounded border border-zinc-800/50">
                                {logs.map((log, i) => (
                                    <motion.div
                                        key={i}
                                        initial={{ opacity: 0, x: -10 }}
                                        animate={{ opacity: 1, x: 0 }}
                                    >
                                        <span className="text-zinc-600 mr-2">
                                            [{log.timestamp.toLocaleTimeString('fr-FR', {
                                                hour: '2-digit',
                                                minute: '2-digit',
                                                second: '2-digit',
                                                fractionalSecondDigits: 3
                                            })}]
                                        </span>
                                        {log.message}
                                    </motion.div>
                                ))}
                                <div className="animate-pulse text-zinc-400">_</div>
                            </div>
                        )}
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

                                <motion.div
                                    initial={{ opacity: 0, scale: 0.95 }}
                                    animate={{ opacity: 1, scale: 1 }}
                                    className="mb-12 max-w-lg mx-auto p-6 bg-zinc-900/40 backdrop-blur-md rounded-2xl border border-white/5 flex items-center justify-between shadow-2xl relative overflow-hidden group"
                                >
                                    {/* Animated Background Glow */}
                                    <div className="absolute -inset-24 bg-orange-500/5 blur-[100px] rounded-full group-hover:bg-orange-500/10 transition-colors duration-1000"></div>

                                    <div className="flex items-center gap-4 relative z-10">
                                        <div className="p-3 bg-orange-500/10 rounded-xl border border-orange-500/20 shadow-inner">
                                            <Scale className="w-6 h-6 text-orange-500" />
                                        </div>
                                        <div>
                                            <h3 className="text-xs font-bold text-zinc-400 uppercase tracking-wider">Poids Total Plastique estimé (DB + IA)</h3>
                                            <p className="text-[10px] text-zinc-600 font-mono mt-1">EMPREINTE RÉCÉPISSÉ</p>
                                        </div>
                                    </div>
                                    <div className="text-right relative z-10">
                                        <span className="text-4xl font-black text-white tabular-nums tracking-tighter">
                                            {totalPlastic.toFixed(2)}
                                            <span className="text-sm ml-2 opacity-40 uppercase">g</span>
                                        </span>
                                    </div>
                                </motion.div>
                                <ReceiptDetails
                                    data={data}
                                    onUpdateItem={(index, updatedItem) => {
                                        setData(prev => {
                                            if (!prev) return prev;
                                            const newItems = [...prev.items];
                                            newItems[index] = { ...newItems[index], ...updatedItem };
                                            return { ...prev, items: newItems };
                                        });
                                    }}
                                />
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

export default Home;
