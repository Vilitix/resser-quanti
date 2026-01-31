import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Check, ShoppingBag, Store, Info, Package, Scale, ChevronRight } from 'lucide-react';

export default function ReceiptDetails({ data }) {
    const [selectedId, setSelectedId] = useState(null);

    if (!data) return null;

    const { chain, items } = data;

    const container = {
        hidden: { opacity: 0 },
        show: {
            opacity: 1,
            transition: {
                staggerChildren: 0.05
            }
        }
    };

    const itemAnim = {
        hidden: { opacity: 0, x: -20 },
        show: { opacity: 1, x: 0 }
    };

    const selectedItem = selectedId !== null ? items[selectedId] : null;

    return (
        <motion.div
            initial={{ opacity: 0, y: 50 }}
            animate={{ opacity: 1, y: 0 }}
            className="w-full max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-3 gap-8"
        >
            {/* Items List */}
            <div className={`lg:col-span-2 bg-zinc-900/40 backdrop-blur-md rounded-2xl overflow-hidden border border-white/5 shadow-2xl font-mono flex flex-col transition-all duration-500`}>
                <div className="bg-white/5 px-6 py-4 border-b border-white/5 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-zinc-400 tracking-widest uppercase">{chain}</span>
                    </div>
                </div>

                <div className="p-4 md:p-6 overflow-y-auto max-h-[600px] scrollbar-hide">
                    <motion.div
                        variants={container}
                        initial="hidden"
                        animate="show"
                        className="space-y-1"
                    >
                        {items.length === 0 && (
                            <div className="py-12 text-center text-zinc-500 italic">
                                NO_DATA_DETECTED
                            </div>
                        )}
                        {items.map((item, index) => {
                            const hasPlastic = item.plastic_info?.has_plastic;
                            const isSelected = selectedId === index;

                            return (
                                <motion.button
                                    key={index}
                                    variants={itemAnim}
                                    onClick={() => setSelectedId(isSelected ? null : index)}
                                    className={`group flex items-center gap-4 w-full text-left py-3 px-4 rounded-xl border transition-all duration-300 ${isSelected
                                        ? 'bg-white/[0.04] border-zinc-700 shadow-sm'
                                        : 'hover:bg-white/[0.02] border-transparent hover:border-white/5'
                                        }`}
                                >
                                    <span className={`text-xs tabular-nums w-5 font-bold ${isSelected ? 'text-zinc-200' : 'text-zinc-700'}`}>
                                        {(index + 1).toString().padStart(2, '0')}
                                    </span>
                                    <div className="flex flex-col flex-1 min-w-0">
                                        <span className={`text-sm truncate uppercase tracking-tight font-medium transition-colors ${isSelected ? 'text-white' : 'text-zinc-400 group-hover:text-zinc-200'
                                            }`}>
                                            {item.ocr_name}
                                        </span>
                                        {item.db_name && (
                                            <span className="text-[10px] text-zinc-600 truncate opacity-70">
                                                ID: {item.db_name}
                                            </span>
                                        )}
                                    </div>

                                    {hasPlastic && (
                                        <div className="flex items-center gap-2 shrink-0">
                                            <span className="text-[9px] font-bold text-orange-500/80 bg-orange-500/5 px-1.5 py-0.5 rounded uppercase">Plastic</span>
                                        </div>
                                    )}

                                    <div className={`ml-4 transition-all duration-300 ${isSelected ? 'rotate-90 text-zinc-400' : 'opacity-0 group-hover:opacity-100 text-zinc-700'}`}>
                                        <ChevronRight className="w-4 h-4" />
                                    </div>
                                </motion.button>
                            );
                        })}
                    </motion.div>
                </div>

                <div className="px-6 py-3 bg-white/[0.01] border-t border-white/5 flex justify-between items-center">
                    <div className="text-[10px] text-zinc-700 font-bold uppercase tracking-[0.2em]">End of list</div>
                    <div className="text-[10px] text-zinc-500 tabular-nums">Items: {items.length}</div>
                </div>
            </div>

            {/* Details Panel */}
            <div className="lg:col-span-1">
                <AnimatePresence mode="wait">
                    {selectedItem ? (
                        <motion.div
                            key={selectedId}
                            initial={{ opacity: 0, x: 20 }}
                            animate={{ opacity: 1, x: 0 }}
                            exit={{ opacity: 0, x: 20 }}
                            className="bg-zinc-900/40 backdrop-blur-xl rounded-2xl border border-white/5 p-6 shadow-2xl sticky top-8"
                        >
                            <div className="flex items-center gap-3 mb-6">
                                <div className="p-2 bg-white/5 rounded-lg border border-white/5">
                                    <Info className="w-5 h-5 text-zinc-400" />
                                </div>
                                <div>
                                    <h3 className="text-sm font-bold text-white uppercase tracking-wider">Détails du produit</h3>
                                    <p className="text-[10px] text-zinc-600 font-mono">CODE: {selectedItem.code || 'UNKNOWN'}</p>
                                </div>
                            </div>

                            <div className="space-y-6">
                                <section>
                                    <label className="text-[10px] uppercase font-bold text-zinc-600 tracking-widest mb-2 block">Correspondance Base de données</label>
                                    <div className="bg-white/[0.02] rounded-xl p-4 border border-white/5">
                                        <p className="text-xs text-zinc-400 leading-relaxed italic">
                                            "{selectedItem.db_name || 'Aucun résultat trouvé dans O.F.F.'}"
                                        </p>
                                    </div>
                                </section>

                                {selectedItem.plastic_info?.has_plastic ? (
                                    <section className="space-y-4">
                                        <label className="text-[10px] uppercase font-bold text-zinc-600 tracking-widest block">Composition Plastique</label>

                                        <div className="space-y-3">
                                            {selectedItem.plastic_info.details.map((detail, idx) => (
                                                <div key={idx} className="bg-white/[0.02] rounded-xl p-4 border border-white/5 hover:bg-white/[0.04] transition-colors">
                                                    <div className="flex items-center justify-between mb-2">
                                                        <div className="flex items-center gap-2">
                                                            <Package className="w-3 h-3 text-zinc-600" />
                                                            <span className="text-[11px] font-bold text-zinc-400 uppercase">{detail.shape}</span>
                                                        </div>
                                                        {detail.weight && (
                                                            <div className="flex items-center gap-1.5 px-2 py-0.5 bg-orange-500/5 rounded">
                                                                <Scale className="w-2.5 h-2.5 text-orange-900/60" />
                                                                <span className="text-[9px] font-bold text-zinc-400">{detail.weight}g</span>
                                                            </div>
                                                        )}
                                                    </div>
                                                    <p className="text-[10px] text-zinc-600 lowercase font-mono">{detail.material}</p>
                                                </div>
                                            ))}
                                        </div>

                                        <div className="mt-8 pt-6 border-t border-white/5">
                                            <div className="flex items-center justify-between">
                                                <span className="text-[10px] font-bold text-zinc-600 uppercase">Poids Total Plastique</span>
                                                <span className="text-xl font-black text-white tabular-nums">
                                                    {selectedItem.plastic_info.total_plastic_weight?.toFixed(2) || '0.00'}
                                                    <span className="text-xs ml-1 opacity-40">g</span>
                                                </span>
                                            </div>
                                        </div>
                                    </section>
                                ) : selectedItem.code ? (
                                    <div className="bg-white/[0.02] rounded-xl p-6 border border-white/5 text-center">
                                        <div className="w-10 h-10 bg-white/5 rounded-full flex items-center justify-center mx-auto mb-3">
                                            <Check className="w-5 h-5 text-zinc-500" />
                                        </div>
                                        <p className="text-xs text-zinc-400 font-bold uppercase">Aucun Plastique Détecté</p>
                                        <p className="text-[10px] text-zinc-600 mt-1 uppercase">Emballage respectueux</p>
                                    </div>
                                ) : null}
                            </div>
                        </motion.div>
                    ) : (
                        <div className="h-full flex flex-col items-center justify-center text-center p-12 bg-white/[0.01] rounded-2xl border border-dashed border-white/5">
                            <ShoppingBag className="w-10 h-10 text-zinc-800 mb-4" />
                            <p className="text-[10px] text-zinc-700 uppercase font-bold tracking-widest leading-loose">Sélectionnez un article<br />pour voir les détails</p>
                        </div>
                    )}
                </AnimatePresence>
            </div>
        </motion.div>
    );
}
