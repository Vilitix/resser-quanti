import React from 'react';
import { motion } from 'framer-motion';
import { Check, ShoppingBag, Store } from 'lucide-react';

export default function ReceiptDetails({ data }) {
    if (!data) return null;

    const { chain, items } = data;

    const container = {
        hidden: { opacity: 0 },
        show: {
            opacity: 1,
            transition: {
                staggerChildren: 0.1
            }
        }
    };

    const itemAnim = {
        hidden: { opacity: 0, x: -20 },
        show: { opacity: 1, x: 0 }
    };

    return (
        <motion.div
            initial={{ opacity: 0, y: 50 }}
            animate={{ opacity: 1, y: 0 }}
            className="w-full max-w-4xl mx-auto"
        >
            <div className="bg-slate-950/40 backdrop-blur-md rounded-2xl overflow-hidden border border-white/5 shadow-2xl font-mono">
                {/* Clean technical header */}
                <div className="bg-white/5 px-6 py-4 border-b border-white/5 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        <div className="w-2 h-2 rounded-full bg-blue-500 animate-pulse"></div>
                        <span className="text-xs font-bold text-slate-400 tracking-widest uppercase">{chain}</span>
                    </div>
                    <div className="text-[10px] text-slate-600 tracking-tighter uppercase whitespace-nowrap">
                        Ref: {Math.random().toString(36).substring(7).toUpperCase()}
                    </div>
                </div>

                {/* Content */}
                <div className="p-4 md:p-8">
                    <motion.div
                        variants={container}
                        initial="hidden"
                        animate="show"
                        className="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-1"
                    >
                        {items.length === 0 && (
                            <div className="col-span-2 py-12 text-center text-slate-500 italic">
                                NO_DATA_DETECTED
                            </div>
                        )}
                        {items.map((item, index) => (
                            <motion.button
                                key={index}
                                variants={itemAnim}
                                onClick={() => console.log(`Details for: ${item}`)}
                                className="group flex items-center gap-4 w-full text-left py-2 px-3 hover:bg-white/5 rounded-lg border border-transparent hover:border-white/5 transition-all duration-200"
                            >
                                <span className="text-slate-700 text-xs tabular-nums w-4">{(index + 1).toString().padStart(2, '0')}</span>
                                <span className="text-slate-300 group-hover:text-blue-400 group-hover:translate-x-1 transition-all duration-300 text-sm truncate uppercase tracking-tight">
                                    {item}
                                </span>
                                <div className="ml-auto flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                                    <div className="h-px w-8 bg-blue-500/30"></div>
                                    <span className="text-blue-500 text-[10px] font-bold">VIEW</span>
                                </div>
                            </motion.button>
                        ))}
                    </motion.div>
                </div>

                {/* Technical footer */}
                <div className="px-6 py-3 bg-white/[0.02] border-t border-white/5 flex justify-between items-center">
                    <div className="text-[10px] text-slate-600 font-bold uppercase tracking-[0.2em]">End of buffer</div>
                    <div className="text-[10px] text-slate-400 tabular-nums">Items: {items.length} | Status: OK</div>
                </div>
            </div>
        </motion.div>
    );
}
