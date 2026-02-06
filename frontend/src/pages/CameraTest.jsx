import React, { useState, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import BarcodeScanner from '../components/BarcodeScanner';

export default function CameraTest() {
    const [scannedResult, setScannedResult] = useState(null);
    const navigate = useNavigate();

    const handleScan = useCallback((result) => {
        setScannedResult(result);
    }, []);

    return (
        <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col items-center justify-center p-4">
            <Link to="/" className="absolute top-4 left-4 flex items-center gap-2 text-zinc-500 hover:text-white transition-colors">
                <ArrowLeft className="w-4 h-4" />
                <span className="text-xs font-bold uppercase tracking-widest">Retour</span>
            </Link>

            <div className="w-full max-w-md space-y-8">
                <div className="text-center">
                    <h1 className="text-2xl font-medium text-white mb-2">Test Caméra</h1>
                    <p className="text-zinc-500 text-sm">Scannez un code-barres pour voir le résultat ci-dessous.</p>
                </div>

                <div className="bg-zinc-900/50 p-6 rounded-2xl border border-zinc-800">
                    <BarcodeScanner
                        onScan={handleScan}
                        onClose={() => navigate('/')}
                    />
                </div>

                {scannedResult && (
                    <div className="p-6 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-center animate-in slide-in-from-bottom-4 fade-in duration-500">
                        <p className="text-[10px] text-emerald-500/70 font-bold uppercase tracking-widest mb-2">Code Identifié</p>
                        <p className="text-2xl font-mono text-emerald-400 break-all">{scannedResult}</p>
                    </div>
                )}
            </div>
        </div>
    );
}
