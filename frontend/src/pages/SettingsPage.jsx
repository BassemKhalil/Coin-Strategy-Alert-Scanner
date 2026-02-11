import React from 'react';
import { Card } from '../components/Common';
import { ExchangeSettings } from '../components/ExchangeSettings';
import { EXCHANGES } from '../config';

export function SettingsPage({ exchangeSettings, onSaveSettings, onTestExchange }) {
  return (
    <div className="settings-page">
      <Card title="Exchange API Settings">
        <div className="exchange-settings-grid">
          {EXCHANGES.map(ex => (
            <ExchangeSettings
              key={ex.id}
              exchange={ex}
              settings={exchangeSettings[ex.id]}
              onSave={onSaveSettings}
              onTest={onTestExchange}
            />
          ))}
        </div>
      </Card>
    </div>
  );
}
