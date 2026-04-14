import { useState } from 'react'
import ModelCheckPanel from './components/ModelCheckPanel'
import TrainingPanel from './components/TrainingPanel'
import DatasetPanel from './components/DatasetPanel'

const TABS = ['Model Check', 'Dataset', 'Training']

export default function App() {
  const [activeTab, setActiveTab] = useState('Model Check')

  return (
    <div className="min-h-screen bg-gray-100">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 px-6 py-4 flex items-center gap-4">
        <div>
          <h1 className="text-xl font-bold text-gray-800">ThanhNien NLP</h1>
          <p className="text-xs text-gray-400">Hallucination Detection</p>
        </div>
        <nav className="ml-8 flex gap-1">
          {TABS.map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-1.5 text-sm rounded-lg font-medium transition-colors ${
                activeTab === tab
                  ? 'bg-blue-600 text-white'
                  : 'text-gray-600 hover:bg-gray-100'
              }`}
            >
              {tab}
            </button>
          ))}
        </nav>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8">
        {activeTab === 'Model Check' && <ModelCheckPanel />}
        {activeTab === 'Dataset'     && <DatasetPanel />}
        {activeTab === 'Training'    && <TrainingPanel />}
      </main>
    </div>
  )
}
