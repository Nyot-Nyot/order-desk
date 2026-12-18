/**
 * Minimal loader for Meta's Facebook JS SDK used by WhatsApp Embedded Signup.
 *
 * The SDK is loaded on demand (only when the owner clicks "Hubungkan WhatsApp
 * Resmi") so pages that never touch the official WhatsApp flow stay fast.
 */

declare global {
  interface Window {
    fbAsyncInit?: () => void;
    FB?: {
      init: (options: { appId: string; version: string }) => void;
      requestEmbeddedSignup?: (options: {
        config_id: string;
        responseHandler: (response: {
          authResponse?: { code?: string };
          code?: string;
          waba_id?: string;
        }) => void;
      }) => void;
    };
  }
}

const SDK_VERSION = "v21.0";

let sdkPromise: Promise<void> | null = null;

function loadFbSdk(appId: string): Promise<void> {
  if (sdkPromise) return sdkPromise;

  sdkPromise = new Promise<void>((resolve, reject) => {
    if (window.FB) {
      resolve();
      return;
    }
    window.fbAsyncInit = () => {
      window.FB?.init({ appId, version: SDK_VERSION });
      resolve();
    };
    const script = document.createElement("script");
    script.async = true;
    script.defer = true;
    script.crossOrigin = "anonymous";
    script.src = `https://connect.facebook.net/en_US/sdk.js`;
    script.onerror = () => {
      sdkPromise = null;
      reject(new Error("Gagal memuat Facebook SDK — periksa koneksi internet."));
    };
    document.head.appendChild(script);
    // Older SDK builds sometimes call fbAsyncInit before our assignment wins;
    // this keeps the promise resolvable either way.
    window.fbAsyncInit = () => {
      window.FB?.init({ appId, version: SDK_VERSION });
      resolve();
    };
  });
  return sdkPromise;
}

export interface EmbeddedSignupResponse {
  code: string;
  wabaId: string | null;
}

/**
 * Open Meta's Embedded Signup dialog and resolve with the exchange `code`.
 * Rejects when the owner closes the dialog or Meta returns no code.
 */
export async function requestEmbeddedSignup(options: {
  appId: string;
  configId: string;
}): Promise<EmbeddedSignupResponse> {
  await loadFbSdk(options.appId);
  const fb = window.FB;
  if (!fb?.requestEmbeddedSignup) {
    throw new Error("Facebook SDK versi ini tidak mendukung Embedded Signup.");
  }

  const requestFn = fb.requestEmbeddedSignup;
  return new Promise<EmbeddedSignupResponse>((resolve, reject) => {
    let settled = false;
    requestFn({
      config_id: options.configId,
      responseHandler: (response) => {
        const code = response.code ?? response.authResponse?.code ?? null;
        if (!code) {
          if (!settled) {
            settled = true;
            reject(new Error("Pendaftaran WhatsApp dibatalkan atau tidak mendapat kode."));
          }
          return;
        }
        if (!settled) {
          settled = true;
          resolve({ code, wabaId: response.waba_id ?? null });
        }
      },
    });
  });
}