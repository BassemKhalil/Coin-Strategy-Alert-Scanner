import { describe, it, expect, vi, beforeEach } from 'vitest';
import { api } from './useApi';

describe('api', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('returns parsed JSON on success', async () => {
    const mockResponse = { signals: [] };
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockResponse),
    });

    const result = await api('/api/signals');
    expect(result).toEqual(mockResponse);
    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/signals'),
      expect.any(Object)
    );
  });

  it('passes options through to fetch', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ status: 'ok' }),
    });

    await api('/api/scanner/start', {
      method: 'POST',
      body: JSON.stringify({ exchanges: ['binance'] }),
    });

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/scanner/start'),
      expect.objectContaining({ method: 'POST' })
    );
  });

  it('throws error with message from backend on failure', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      statusText: 'Bad Request',
      json: () => Promise.resolve({ message: 'Strategy not found', code: 'STRATEGY_NOT_FOUND' }),
    });

    await expect(api('/api/scanner/start')).rejects.toThrow('Strategy not found');
  });

  it('throws error with detail when message absent', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
      json: () => Promise.resolve({ detail: 'Something failed' }),
    });

    await expect(api('/api/test')).rejects.toThrow('Something failed');
  });

  it('throws error with statusText as fallback', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
      json: () => Promise.resolve({}),
    });

    await expect(api('/api/test')).rejects.toThrow('Internal Server Error');
  });

  it('sets error code and status on thrown error', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      statusText: 'Conflict',
      json: () => Promise.resolve({ message: 'Already running', code: 'SCANNER_ALREADY_RUNNING' }),
    });

    try {
      await api('/api/scanner/start');
    } catch (err) {
      expect(err.code).toBe('SCANNER_ALREADY_RUNNING');
      expect(err.status).toBe(409);
    }
  });
});
