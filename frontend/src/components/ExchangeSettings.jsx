import React, { useState } from 'react';

export function ExchangeSettings({ exchange, settings, onSave, onTest }) {
  const [form, setForm] = useState({
    api_key: settings?.api_key || '',
    api_secret: '',
    testnet: settings?.testnet ?? true,
    enabled: settings?.enabled ?? false,
    position_size_usdt: settings?.position_size_usdt || 100,
    auto_trade: settings?.auto_trade ?? false,
  });
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const result = await onTest(exchange.id);
      setTestResult(result);
    } catch (error) {
      setTestResult({ success: false, error: error.message });
    }
    setTesting(false);
  };

  return (
    <div className="exchange-settings">
      <h4>{exchange.name}</h4>
      <div className="form-group">
        <label>API Key</label>
        <input type="text" value={form.api_key}
          onChange={(e) => setForm({ ...form, api_key: e.target.value })}
          placeholder="Enter API Key" />
      </div>
      <div className="form-group">
        <label>API Secret</label>
        <input type="password" value={form.api_secret}
          onChange={(e) => setForm({ ...form, api_secret: e.target.value })}
          placeholder={settings?.api_secret ? '\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022' : 'Enter API Secret'} />
      </div>
      <div className="form-row">
        <div className="form-group">
          <label>Position Size (USDT)</label>
          <input type="number" value={form.position_size_usdt}
            onChange={(e) => setForm({ ...form, position_size_usdt: parseFloat(e.target.value) })} />
        </div>
      </div>
      <div className="checkbox-row">
        <label className="checkbox-label">
          <input type="checkbox" checked={form.testnet}
            onChange={(e) => setForm({ ...form, testnet: e.target.checked })} />Testnet
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={form.enabled}
            onChange={(e) => setForm({ ...form, enabled: e.target.checked })} />Enabled
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={form.auto_trade}
            onChange={(e) => setForm({ ...form, auto_trade: e.target.checked })} />Auto Trade
        </label>
      </div>
      {testResult && (
        <div className={`test-result ${testResult.success ? 'success' : 'error'}`}>
          {testResult.success ? '\u2713 Connected!' : `\u2717 ${testResult.error || testResult.message}`}
        </div>
      )}
      <div className="button-row">
        <button className="btn btn-secondary" onClick={handleTest} disabled={testing}>
          {testing ? 'Testing...' : 'Test'}
        </button>
        <button className="btn btn-primary" onClick={() => onSave({
          exchange: exchange.id, ...form,
          api_secret: form.api_secret || settings?.api_secret || '',
        })}>Save</button>
      </div>
    </div>
  );
}
