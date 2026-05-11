import React, { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Check, X, ShoppingBag, Store, Info, Package, Scale, ChevronRight, Database, Camera, ArrowLeft, Sparkles, Upload } from 'lucide-react';
import BarcodeScanner from './BarcodeScanner';

const OFFImage = ({ barcode }) => {
    const [imageUrl, setImageUrl] = useState(null);
    const [loading, setLoading] = useState(true);
    const fileInputRef = useRef(null);
    const [uploading, setUploading] = useState(false);

    useEffect(() => {
        if (!barcode) return;
        setLoading(true);
        // Reset image URL when barcode changes
        setImageUrl(null);
        fetch(`https://world.openfoodfacts.org/api/v0/product/${barcode}.json`)
            .then(res => res.json())
            .then(data => {
                if (data && data.product && data.product.image_front_url) {
                    setImageUrl(data.product.image_front_url);
                } else if (data && data.product && data.product.image_url) {
                    setImageUrl(data.product.image_url);
                }
            })
            .catch(err => console.error("Error fetching OFF image", err))
            .finally(() => setLoading(false));
    }, [barcode]);

    const handleFileUpload = async (event) => {
        const file = event.target.files[0];
        if (!file) return;

        setUploading(true);
        const formData = new FormData();
        formData.append('barcode', barcode);
        formData.append('file', file);

        try {
            const response = await fetch('/api/product/image', {
                method: 'POST',
                body: formData,
            });

            if (response.ok) {
                const result = await response.json();
                console.log("Image uploaded successfully:", result);
                // Create object URL to show the uploaded image immediately
                setImageUrl(URL.createObjectURL(file));
            } else {
                console.error("Failed to upload image");
            }
        } catch (error) {
            console.error("Error uploading image:", error);
        } finally {
            setUploading(false);
        }
    };

    if (loading) {
        return <div className="w-32 h-32 mx-auto bg-white/5 animate-pulse rounded-xl mb-4 flex items-center justify-center text-[10px] text-zinc-500">Chargement...</div>;
    }

    return (
        <div className="mb-6 flex flex-col items-center">
            {imageUrl ? (
                <img src={imageUrl} alt="Produit Open Food Facts" className="max-h-48 rounded-xl object-contain bg-white/5 p-2 border border-white/10 shadow-lg" />
            ) : (
                <div className="w-32 h-32 mx-auto bg-white/5 rounded-xl flex flex-col items-center justify-center text-zinc-500 border border-white/10 shadow-lg">
                    <Camera className="w-8 h-8 opacity-50 mb-2" />
                </div>
            )}
            <input 
                type="file" 
                ref={fileInputRef} 
                onChange={handleFileUpload} 
                accept="image/*" 
                className="hidden" 
            />
            <button 
                onClick={(e) => { e.preventDefault(); fileInputRef.current.click(); }}
                disabled={uploading}
                className="mt-3 px-3 py-1.5 flex items-center gap-2 text-[10px] font-bold uppercase tracking-wider bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors border border-white/10"
            >
                {uploading ? (
                    "Upload..."
                ) : (
                    <>
                        <Upload className="w-3.5 h-3.5" />
                        {imageUrl ? "Remplacer l'image" : "Ajouter une image"}
                    </>
                )}
            </button>
        </div>
    );
};

export default function ReceiptDetails({ data, onUpdateItem }) {
    const [selectedId, setSelectedId] = useState(null);
    const [confirmedItems, setConfirmedItems] = useState({}); // { index: 'confirmed' | 'rejected' }

    const [rejectedItemIndex, setRejectedItemIndex] = useState(null);
    const [isScanning, setIsScanning] = useState(false);
    const [scannedBarcode, setScannedBarcode] = useState(null);

    // added for plastic manual input
    const [showPlasticForm, setShowPlasticForm] = useState(false);
    const [isSubmittingPlastic, setIsSubmittingPlastic] = useState(false);
    const [plasticFormData, setPlasticFormData] = useState({
        barcode: '',
        material: '',
        weight: '',
        units: 1
    });

    if (!data) return null;

    const { chain, items } = data;
    const selectedItem = selectedId !== null ? items[selectedId] : null;

    const handleConfirm = async (e, index, item, manualBarcode = null, skipReset = false) => {
        if (e) e.stopPropagation();
        const barcodeToSave = manualBarcode || item.code;
        try {
            const apiUrl = `/api/mapping/confirm?item_name=${encodeURIComponent(item.ocr_name)}&chain=${encodeURIComponent(chain)}&barcode=${encodeURIComponent(barcodeToSave)}`;
            const response = await fetch(apiUrl, { method: 'POST' });
            if (response.ok) {
                const result = await response.json();
                if (result.item_update && onUpdateItem) {
                    onUpdateItem(index, result.item_update);
                }
                setConfirmedItems(prev => ({ ...prev, [index]: 'confirmed' }));
                if (!skipReset) {
                    resetState();
                }
            }
        } catch (err) {
            console.error("Failed to confirm mapping:", err);
        }
    };

    const handleRejectClick = (e, index) => {
        e.stopPropagation();
        setSelectedId(index);
        setRejectedItemIndex(index);
        setIsScanning(false);
        setScannedBarcode(null);
    };

    const startScanner = (e) => {
        e.stopPropagation();
        setIsScanning(true);
    };

    const handleScan = (barcode) => {
        setScannedBarcode(barcode);
        setIsScanning(false);
    };

    const onBarcodeScanned = React.useCallback((barcode) => {
        setScannedBarcode(barcode);
        setIsScanning(false);
        // Immediately confirm the scanned product for this item
        // Pass skipReset=true so we can show the Success UI
        handleConfirm(null, selectedId, selectedItem, barcode, true);
    }, [selectedId, selectedItem]); // Dependencies

    const resetState = () => {
        setRejectedItemIndex(null);
        setIsScanning(false);
        setScannedBarcode(null);
        setSelectedId(null);
        setShowPlasticForm(false); // added to close form(for manual plastic input)
    };

    const handlePlasticSubmit = async (e) => {
        e.preventDefault();
        setIsSubmittingPlastic(true);
        try {
            const response = await fetch('/api/plastic/add', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    barcode: plasticFormData.barcode,
                    material: plasticFormData.material,
                    weight: parseFloat(plasticFormData.weight),
                    units: parseInt(plasticFormData.units, 10)
                })
            });

            if (response.ok) {
                const result = await response.json();
                // Update the UI with the newly fetched plastic info
                if (onUpdateItem) {
                    onUpdateItem(selectedId, {
                        ...selectedItem,
                        plastic_info: result.plastic_info,
                        code: plasticFormData.barcode
                    });
                }
                setConfirmedItems(prev => ({ ...prev, [selectedId]: 'confirmed' }));
                resetState();
            } else {
                console.error("Failed to save plastic data");
            }
        } catch (err) {
            console.error("Network error submitting plastic data:", err);
        } finally {
            setIsSubmittingPlastic(false);
        }
    };

    const finalizeRejectSession = (e, index) => {
        if (e) e.stopPropagation();
        setConfirmedItems(prev => ({ ...prev, [index]: 'rejected' }));
        resetState();
    };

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
                        <span className="text-xs font-bold text-zinc-400 tracking-widest uppercase text-white">{chain}</span>
                    </div>
                    {data.stats?.total_duration && (
                        <div className="text-[10px] font-mono text-zinc-500 bg-white/5 px-2 py-1 rounded border border-white/5 flex items-center gap-1.5">
                            <span className="w-1 h-1 rounded-full bg-zinc-700 animate-pulse"></span>
                            {data.stats.total_duration}s
                        </div>
                    )}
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
                        
                        <div className="space-y-1">
                            {items.map((item, index) => {
                                const hasPlastic = item.plastic_info?.has_plastic;
                                const isSelected = selectedId === index;
                                const isFuzzy = item.source === 'fuzzy';
                                const isNotFound = item.source === 'fuzzy_low_score' || item.source === 'not_found';
                                const confirmationStatus = confirmedItems[index];

                                return (
                                    <motion.div
                                        key={index}
                                                variants={itemAnim}
                                                onClick={() => {
                                                    if (isNotFound) return;
                                                    if (rejectedItemIndex !== index) {
                                                        setSelectedId(isSelected ? null : index);
                                                        setRejectedItemIndex(null);
                                                    }
                                                }}
                                                className={`group flex items-center gap-4 w-full text-left py-3 px-4 rounded-xl border transition-all duration-300 ${isNotFound ? 'cursor-not-allowed opacity-50' : 'cursor-pointer'} ${isSelected
                                                    ? 'bg-white/[0.04] border-zinc-700 shadow-sm'
                                                    : 'hover:bg-white/[0.02] border-transparent hover:border-white/5'
                                                    }`}
                                            >
                                                <span className={`text-xs tabular-nums w-5 font-bold ${isSelected ? 'text-zinc-200' : 'text-zinc-700'}`}>
                                                    {(index + 1).toString().padStart(2, '0')}
                                                </span>
                                                <div className="flex flex-col flex-1 min-w-0">
                                                    <div className="flex items-center gap-2">
                                                        <span className={`text-sm truncate uppercase tracking-tight font-medium transition-colors ${isSelected ? 'text-white' : 'text-zinc-400 group-hover:text-zinc-200'
                                                            }`}>
                                                            {item.ocr_name}
                                                        </span>
                                                        {item.source === 'mapping' && (
                                                            <Database className="w-3 h-3 text-zinc-600" title="Found in local DB" />
                                                        )}
                                                    </div>
                                                    {isNotFound && (
                                                        <span className="text-[10px] text-red-500/70 truncate uppercase font-bold tracking-wider block mt-1">
                                                            X Not Found
                                                        </span>
                                                    )}
                                                    {!isNotFound && item.db_name && (
                                                        <span className="text-[10px] text-zinc-600 truncate opacity-70 block">
                                                            ID: {item.db_name}
                                                        </span>
                                                    )}
                                                    {item.raw_line && (
                                                        <span className="text-[10px] text-zinc-800 truncate italic block">
                                                            Ticket: {item.raw_line}
                                                        </span>
                                                    )}
                                                </div>

                                                {/* Action Buttons for Fuzzy Matches */}
                                                {isFuzzy && !item.is_bulk && !confirmationStatus && (
                                                    <div className="flex items-center gap-1">
                                                        <button
                                                            onClick={(e) => handleConfirm(e, index, item)}
                                                            className="p-1.5 rounded-lg bg-green-500/10 hover:bg-green-500/20 text-green-500/60 hover:text-green-500 transition-colors"
                                                            title="Confirm & Save to Mapping DB"
                                                        >
                                                            <Check className="w-3.5 h-3.5" />
                                                        </button>
                                                        <button
                                                            onClick={(e) => handleRejectClick(e, index)}
                                                            className="p-1.5 rounded-lg bg-red-500/10 hover:bg-red-500/20 text-red-500/60 hover:text-red-500 transition-colors"
                                                            title="Ignore"
                                                        >
                                                            <X className="w-3.5 h-3.5" />
                                                        </button>
                                                    </div>
                                                )}

                                                {item.is_bulk && (
                                                    <div className="flex items-center gap-1 text-[10px] font-bold text-yellow-500/80 bg-yellow-500/5 px-2 py-1 rounded uppercase">
                                                        <Scale className="w-3 h-3" /> Vrac
                                                    </div>
                                                )}

                                                {confirmationStatus === 'confirmed' && (
                                                    <div className="flex items-center gap-1 text-[10px] font-bold text-green-500/80 bg-green-500/5 px-2 py-1 rounded uppercase">
                                                        <Check className="w-3 h-3" /> Saved
                                                    </div>
                                                )}

                                                {confirmationStatus === 'rejected' && (
                                                    <div className="flex items-center gap-1 text-[10px] font-bold text-red-500/80 bg-red-500/5 px-2 py-1 rounded uppercase">
                                                        <X className="w-3 h-3" /> Rejeté
                                                    </div>
                                                )}

                                                {hasPlastic && !isFuzzy && (
                                                    <div className="flex items-center gap-2 shrink-0">
                                                        <span className="text-[9px] font-bold text-orange-500/80 bg-orange-500/5 px-1.5 py-0.5 rounded uppercase">Plastic</span>
                                                    </div>
                                                )}

                                                <div className={`ml-4 transition-all duration-300 ${isSelected ? 'rotate-90 text-zinc-400' : 'opacity-0 group-hover:opacity-100 text-zinc-700'}`}>
                                                    <ChevronRight className="w-4 h-4" />
                                                </div>
                                            </motion.div>
                                );
                            })}
                        </div>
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
                            <div className="flex items-center justify-between mb-6">
                                <div className="flex items-center gap-3">
                                    <div className="p-2 bg-white/5 rounded-lg border border-white/5">
                                        <Info className="w-5 h-5 text-zinc-400" />
                                    </div>
                                    <div>
                                        <h3 className="text-sm font-bold text-white uppercase tracking-wider">Détails du produit</h3>
                                        <p className="text-[10px] text-zinc-600 font-mono">CODE: {selectedItem.is_bulk ? 'N/A' : (selectedItem.code || 'UNKNOWN')}</p>
                                    </div>
                                </div>
                                {rejectedItemIndex !== null && (
                                    <button onClick={resetState} className="text-zinc-600 hover:text-zinc-400 transition-colors">
                                        <ArrowLeft className="w-4 h-4" />
                                    </button>
                                )}
                            </div>

                            <div className="space-y-6">
                                {rejectedItemIndex === selectedId ? (
                                    <div className="space-y-6 animate-in fade-in slide-in-from-right-4 duration-300">
                                        {isScanning ? (
                                            <BarcodeScanner
                                                onScan={onBarcodeScanned}
                                                onClose={() => setIsScanning(false)}
                                            />
                                        ) : scannedBarcode ? (
                                            <section className="bg-green-500/10 border border-green-500/20 rounded-xl p-6 text-center space-y-4 animate-in zoom-in-95 duration-300">
                                                <div className="w-12 h-12 bg-green-500/20 rounded-full flex items-center justify-center mx-auto">
                                                    <Check className="w-6 h-6 text-green-500" />
                                                </div>
                                                <h4 className="text-sm font-bold text-white uppercase tracking-tight">Succès !</h4>
                                                <p className="text-zinc-400 text-xs">Code enregistré : <span className="font-mono text-green-400">{scannedBarcode}</span></p>

                                                <p className="text-[10px] text-zinc-500">
                                                    Le produit a été mis à jour dans la liste.
                                                </p>

                                                <button
                                                    onClick={() => {
                                                        resetState();
                                                    }}
                                                    className="w-full py-3 px-4 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-[10px] font-bold uppercase tracking-widest rounded-lg transition-all mt-4"
                                                >
                                                    Fermer
                                                </button>
                                            </section>
                                        ) : (
                                            <section className="bg-red-500/5 border border-red-500/20 rounded-xl p-6 text-center">
                                                <div className="w-12 h-12 bg-red-500/10 rounded-full flex items-center justify-center mx-auto mb-4">
                                                    <Info className="w-6 h-6 text-red-500" />
                                                </div>
                                                <h4 className="text-sm font-bold text-white uppercase tracking-tight mb-2">
                                                    Êtes-vous sûr que ce n'est pas ce produit ?
                                                </h4>

                                                {selectedItem.code && (
                                                    <div className="flex flex-col items-center">
                                                        <OFFImage barcode={selectedItem.code} />
                                                        <a
                                                            href={`https://fr.openfoodfacts.org/produit/${selectedItem.code}`}
                                                            target="_blank"
                                                            rel="noopener noreferrer"
                                                            className="inline-flex items-center gap-2 text-[10px] text-zinc-400 hover:text-white transition-colors underline underline-offset-4 mb-6"
                                                        >
                                                            Vérifier sur Open Food Facts <ChevronRight className="w-3 h-3" />
                                                        </a>
                                                    </div>
                                                )}

                                                {!showPlasticForm ? (
                                                    <div className="space-y-3">
                                                        <button
                                                            onClick={(e) => startScanner(e)}
                                                            className="w-full py-3 px-4 bg-red-500/10 hover:bg-red-500/20 text-red-500 text-[10px] font-bold uppercase tracking-widest rounded-lg border border-red-500/20 transition-all flex items-center justify-center gap-2"
                                                        >
                                                            <Camera className="w-3.5 h-3.5" />
                                                            Ce n'est pas mon produit
                                                        </button>
                                                        <button
                                                            onClick={(e) => handleConfirm(e, selectedId, selectedItem)}
                                                            className="w-full py-3 px-4 bg-white/5 hover:bg-white/10 text-zinc-400 hover:text-white text-[10px] font-bold uppercase tracking-widest rounded-lg border border-white/10 transition-all"
                                                        >
                                                            C'était en fait mon produit
                                                        </button>

                                                        <button
                                                            onClick={(e) => handleConfirm(e, selectedId, selectedItem, 'VRAC')}
                                                            className="w-full py-3 px-4 bg-yellow-500/10 hover:bg-yellow-500/20 text-yellow-500 text-[10px] font-bold uppercase tracking-widest rounded-lg border border-yellow-500/20 transition-all flex items-center justify-center gap-2"
                                                        >
                                                            <Scale className="w-3.5 h-3.5" />
                                                            C'est du vrac
                                                        </button>

                                                        <button
                                                            onClick={(e) => {
                                                                e.stopPropagation();
                                                                setPlasticFormData(prev => ({ ...prev, barcode: selectedItem.code || '' }));
                                                                setShowPlasticForm(true);
                                                            }}
                                                            className="w-full py-3 px-4 bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 text-[10px] font-bold uppercase tracking-widest rounded-lg border border-blue-500/20 transition-all flex items-center justify-center gap-2"
                                                        >
                                                            <Database className="w-3.5 h-3.5" />
                                                            Ajouter données plastique
                                                        </button>
                                                    </div>
                                                ) : (
                                                    // ADDED: The Manual Input Form
                                                    <form onSubmit={handlePlasticSubmit} className="space-y-4 mt-4 text-left animate-in fade-in duration-300">
                                                        <div>
                                                            <label className="text-[10px] font-bold text-zinc-500 uppercase">Code-barres</label>
                                                            <input
                                                                type="text"
                                                                required
                                                                value={plasticFormData.barcode}
                                                                onChange={e => setPlasticFormData({ ...plasticFormData, barcode: e.target.value })}
                                                                className="w-full bg-zinc-900 border border-zinc-700 rounded-lg p-2 text-xs text-white mt-1"
                                                            />
                                                        </div>
                                                        <div>
                                                            <label className="text-[10px] font-bold text-zinc-500 uppercase">Matériau (ex: PET, PP)</label>
                                                            <input
                                                                type="text"
                                                                required
                                                                value={plasticFormData.material}
                                                                onChange={e => setPlasticFormData({ ...plasticFormData, material: e.target.value })}
                                                                className="w-full bg-zinc-900 border border-zinc-700 rounded-lg p-2 text-xs text-white mt-1"
                                                            />
                                                        </div>
                                                        <div className="grid grid-cols-2 gap-4">
                                                            <div>
                                                                <label className="text-[10px] font-bold text-zinc-500 uppercase">Poids (g)</label>
                                                                <input
                                                                    type="number"
                                                                    step="0.1"
                                                                    required
                                                                    value={plasticFormData.weight}
                                                                    onChange={e => setPlasticFormData({ ...plasticFormData, weight: e.target.value })}
                                                                    className="w-full bg-zinc-900 border border-zinc-700 rounded-lg p-2 text-xs text-white mt-1"
                                                                />
                                                            </div>
                                                            <div>
                                                                <label className="text-[10px] font-bold text-zinc-500 uppercase">Quantité</label>
                                                                <input
                                                                    type="number"
                                                                    min="1"
                                                                    required
                                                                    value={plasticFormData.units}
                                                                    onChange={e => setPlasticFormData({ ...plasticFormData, units: e.target.value })}
                                                                    className="w-full bg-zinc-900 border border-zinc-700 rounded-lg p-2 text-xs text-white mt-1"
                                                                />
                                                            </div>
                                                        </div>
                                                        <div className="flex gap-2 pt-2">
                                                            <button
                                                                type="button"
                                                                onClick={() => setShowPlasticForm(false)}
                                                                className="flex-1 py-2 bg-zinc-800 text-zinc-400 text-[10px] font-bold uppercase rounded-lg"
                                                            >
                                                                Annuler
                                                            </button>
                                                            <button
                                                                type="submit"
                                                                disabled={isSubmittingPlastic}
                                                                className="flex-1 py-2 bg-blue-600 text-white text-[10px] font-bold uppercase rounded-lg flex justify-center items-center"
                                                            >
                                                                {isSubmittingPlastic ? 'Enregistrement...' : 'Sauvegarder'}
                                                            </button>
                                                        </div>
                                                    </form>
                                                )}
                                            </section>
                                        )}
                                    </div>
                                ) : (
                                    <>
                                        {!selectedItem.is_bulk && (
                                            <section>
                                                <div className="flex items-center justify-between mb-2">
                                                    <label className="text-[10px] uppercase font-bold text-zinc-600 tracking-widest">Source de données</label>
                                                    <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded uppercase flex items-center gap-1 ${selectedItem.source === 'mapping'
                                                        ? 'text-blue-500/80 bg-blue-500/5'
                                                        : 'text-purple-500/80 bg-purple-500/5'
                                                        }`}>
                                                        {selectedItem.source === 'mapping' ? (
                                                            <><Database className="w-2.5 h-2.5" /> Local DB</>
                                                        ) : (
                                                            <><Check className="w-2.5 h-2.5" /> Fuzzy Match</>
                                                        )}
                                                    </span>
                                                </div>
                                                <label className="text-[10px] uppercase font-bold text-zinc-600 tracking-widest mb-2 block">Correspondance Base de données</label>
                                                <div className="bg-white/[0.02] rounded-xl p-4 border border-white/5">
                                                    <p className="text-xs text-zinc-400 leading-relaxed italic">
                                                        "{selectedItem.db_name || 'Aucun résultat trouvé dans O.F.F.'}"
                                                    </p>
                                                </div>
                                            </section>
                                        )}

                                        {selectedItem.plastic_info?.has_plastic && (
                                            <section className="space-y-4">
                                                <label className="text-[10px] uppercase font-bold text-zinc-600 tracking-widest block">Composition Plastique</label>

                                                <div className="space-y-3">
                                                    {selectedItem.plastic_info?.details?.map((detail, idx) => (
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
                                            </section>
                                        )}
                                        {selectedItem.estimated_plastic_weight != null && selectedItem.estimated_plastic_weight > 0 && (
                                            <div className="bg-orange-500/10 rounded-xl p-4 border border-orange-500/20 text-center mt-4 mb-4">
                                                <h4 className="text-[10px] font-bold text-orange-500 uppercase">Poids Plastique Estimé (IA)</h4>
                                                <p className="text-xl font-bold text-orange-400 mt-1">{selectedItem.estimated_plastic_weight.toFixed(2)} g</p>
                                            </div>
                                        )}
                                        {(!selectedItem.plastic_info?.has_plastic && selectedItem.is_bulk) && (
                                            <div className="bg-white/[0.02] rounded-xl p-6 border border-white/5 text-center">
                                                <div className="w-10 h-10 bg-white/5 rounded-full flex items-center justify-center mx-auto mb-3">
                                                    <Scale className="w-5 h-5 text-yellow-500/80" />
                                                </div>
                                                <p className="text-xs text-yellow-500/80 font-bold uppercase">Produit en Vrac</p>
                                                <p className="text-[10px] text-zinc-600 mt-1 uppercase">Produit identifié comme en Vrac  </p>
                                            </div>
                                        )}
                                        {(!selectedItem.plastic_info?.has_plastic && !selectedItem.is_bulk && selectedItem.code) && (
                                            <div className="bg-white/[0.02] rounded-xl p-6 border border-white/5 text-center">
                                                <div className="w-10 h-10 bg-white/5 rounded-full flex items-center justify-center mx-auto mb-3">
                                                    <Check className="w-5 h-5 text-zinc-500" />
                                                </div>
                                                <p className="text-xs text-zinc-400 font-bold uppercase">Aucun Plastique Détecté</p>
                                                <p className="text-[10px] text-zinc-600 mt-1 uppercase">Emballage respectueux</p>
                                            </div>
                                        )}
                                    </>
                                )}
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
