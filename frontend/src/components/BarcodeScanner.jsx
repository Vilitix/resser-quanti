import { Html5Qrcode, Html5QrcodeSupportedFormats } from 'html5-qrcode';
import { Camera, X, CheckCircle2, AlertCircle, ScanLine } from 'lucide-react';

export default function BarcodeScanner({ onScan, onClose }) {
    const [cameras, setCameras] = useState([]);
    const [selectedCameraId, setSelectedCameraId] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const scannerRef = useRef(null); // This ref is for the DOM element where the scanner renders
    const html5QrCodeRef = useRef(null); // This ref is for the Html5Qrcode instance

    // Fetch cameras on mount
    useEffect(() => {
        let mounted = true;

        Html5Qrcode.getCameras().then(devices => {
            if (!mounted) return;
            if (devices && devices.length) {
                setCameras(devices);
                // Prefer back camera if available
                const backCamera = devices.find(d => d.label.toLowerCase().includes('back') || d.label.toLowerCase().includes('environment'));
                setSelectedCameraId(backCamera ? backCamera.id : devices[0].id);
            } else {
                setError("Aucune caméra détectée.");
                setLoading(false); // Set loading to false even if no cameras
            }
        }).catch(err => {
            if (!mounted) return;
            console.error("Camera permission error:", err);
            setError("Accès caméra refusé. Vérifiez vos permissions.");
            setLoading(false);
        });

        return () => { mounted = false; };
    }, []);

    // Manage Scanner Instance
    useEffect(() => {
        if (!selectedCameraId) {
            console.log("No camera selected, skipping scanner initialization.");
            return;
        }

        const divId = "reader-custom"; // The ID of the div element where the scanner will render
        const html5QrCode = new Html5Qrcode(divId);
        html5QrCodeRef.current = html5QrCode; // Store the instance in the ref

        const config = {
            fps: 10, // Adjusted FPS as per new code
            qrbox: { width: 250, height: 250 },
            aspectRatio: 1.0,
            formatsToSupport: [
                Html5QrcodeSupportedFormats.EAN_13,
                Html5QrcodeSupportedFormats.EAN_8,
                Html5QrcodeSupportedFormats.UPC_A,
                Html5QrcodeSupportedFormats.UPC_E,
                Html5QrcodeSupportedFormats.CODE_128,
                Html5QrcodeSupportedFormats.QR_CODE
            ]
        };

        const startScanner = async () => {
            console.log("Attempting to start scanner with camera:", selectedCameraId);
            try {
                await html5QrCode.start(
                    selectedCameraId,
                    config,
                    (decodedText) => {
                        console.log("Scan success:", decodedText);
                        onScan(decodedText);
                        // Optional: Pause instead of stop to keep video feed?
                        // User wants to scan, usually we stop after one.
                        html5QrCode.stop().catch(console.error);
                    },
                    (errorMessage) => {
                        // ignore parse errors
                    }
                );
                console.log("Scanner started successfully");
                setLoading(false);
            } catch (err) {
                console.error("Error starting scanner:", err);
                setError("Impossible de démarrer la caméra. " + (err.message || ""));
                setLoading(false);
            }
        };

        startScanner();

        return () => {
            console.log("Unmounting/Cleaning scanner instance.");
            if (html5QrCodeRef.current && html5QrCodeRef.current.isScanning) {
                html5QrCodeRef.current.stop().then(() => {
                    console.log("Scanner stopped.");
                    html5QrCodeRef.current.clear().catch(console.warn);
                }).catch(console.error);
            } else if (html5QrCodeRef.current) {
                html5QrCodeRef.current.clear().catch(console.warn);
            }
            html5QrCodeRef.current = null; // Clear the ref
        };
    }, [selectedCameraId, onScan]);

    if (error) {
        return (
            <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-6 text-center animate-in fade-in">
                <AlertCircle className="w-8 h-8 text-red-500 mx-auto mb-3" />
                <p className="text-xs font-bold text-red-400 uppercase tracking-wide mb-4">{error}</p>
                <div className="flex gap-2 justify-center">
                    <button onClick={() => window.location.reload()} className="px-3 py-1.5 bg-red-500/10 hover:bg-red-500/20 text-red-400 text-[10px] font-bold uppercase rounded-lg transition-colors">
                        Recharger
                    </button>
                    <button onClick={onClose} className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-400 text-[10px] font-bold uppercase rounded-lg transition-colors">
                        Fermer
                    </button>
                </div>
            </div>
        );
    }

    return (
        <div className="space-y-4 animate-in fade-in duration-300">
            <div className="flex items-center justify-between mb-1">
                <div className="flex items-center gap-2">
                    <Camera className="w-4 h-4 text-zinc-400" />
                    <span className="text-[10px] font-bold text-zinc-400 uppercase tracking-widest">Scanner</span>
                </div>
                <button
                    onClick={onClose}
                    className="p-1 hover:bg-white/5 rounded-full transition-colors"
                >
                    <X className="w-4 h-4 text-zinc-600" />
                </button>
            </div>

            <div className="relative overflow-hidden rounded-xl border border-zinc-700 bg-zinc-950 shadow-inner">
                {/* Camera Selection Dropdown (Custom UI) */}
                {cameras.length > 1 && (
                    <div className="absolute top-2 right-2 z-20">
                        <select
                            value={selectedCameraId || ''}
                            onChange={(e) => setSelectedCameraId(e.target.value)}
                            className="bg-black/60 backdrop-blur-md text-white/90 text-[10px] uppercase font-bold py-1.5 pl-3 pr-8 rounded-lg border border-white/10 outline-none appearance-none hover:bg-black/80 transition-colors cursor-pointer"
                            style={{ backgroundImage: `url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 20 20'%3e%3cpath stroke='%23ffffff' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.5' d='M6 8l4 4 4-4'/%3e%3c/svg%3e")`, backgroundPosition: `right 0.2rem center`, backgroundSize: `1.2em 1.2em`, backgroundRepeat: 'no-repeat' }}
                        >
                            {cameras.map(cam => (
                                <option key={cam.id} value={cam.id}>
                                    {cam.label || `Camera ${cam.id.slice(0, 5)}...`}
                                </option>
                            ))}
                        </select>
                    </div>
                )}

                {/* The Scanner Container */}
                <div id="reader-custom" ref={scannerRef} className="w-full aspect-square bg-black"></div>

                {/* Visual Overlay */}
                <div className="absolute inset-0 pointer-events-none border-[3px] border-white/20 rounded-xl">
                    <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-48 h-48 border-2 border-white/50 rounded-lg">
                        <div className="absolute top-0 left-0 w-4 h-4 border-t-2 border-l-2 border-green-500 rounded-tl-lg"></div>
                        <div className="absolute top-0 right-0 w-4 h-4 border-t-2 border-r-2 border-green-500 rounded-tr-lg"></div>
                        <div className="absolute bottom-0 left-0 w-4 h-4 border-b-2 border-l-2 border-green-500 rounded-bl-lg"></div>
                        <div className="absolute bottom-0 right-0 w-4 h-4 border-b-2 border-r-2 border-green-500 rounded-br-lg"></div>
                        <div className="absolute top-1/2 left-0 right-0 h-px bg-green-500/50 shadow-[0_0_10px_rgba(34,197,94,0.5)] animate-scan-y"></div>
                    </div>
                </div>

                {loading && (
                    <div className="absolute inset-0 flex items-center justify-center bg-black/50 z-10">
                        <div className="w-6 h-6 border-2 border-white/20 border-t-white rounded-full animate-spin"></div>
                    </div>
                )}
            </div>

            <p className="text-[9px] text-zinc-600 text-center uppercase tracking-tighter">
                Cadrez le code-barres pour scanner
            </p>
        </div>
    );
}
