import { useCallback, useState } from "react";

export interface Position {
  latitude: number;
  longitude: number;
  accuracy: number;
}

export function getPosition(): Promise<Position> {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      reject(new Error("This browser can't share its location."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ latitude: p.coords.latitude, longitude: p.coords.longitude, accuracy: p.coords.accuracy }),
      (e) =>
        reject(
          new Error(
            e.code === e.PERMISSION_DENIED
              ? "Location permission was denied. Allow location for this site in the browser and try again."
              : "Couldn't get your location. Check that location services are on and try again.",
          ),
        ),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 },
    );
  });
}

/** Browser GPS position (works on http://localhost and on HTTPS sites). */
export function useGeolocation() {
  const [position, setPosition] = useState<Position | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [locating, setLocating] = useState(false);

  const locate = useCallback(async () => {
    setLocating(true);
    setError(null);
    try {
      const p = await getPosition();
      setPosition(p);
      return p;
    } catch (e) {
      setError((e as Error).message);
      return null;
    } finally {
      setLocating(false);
    }
  }, []);

  return { position, error, locating, locate };
}
