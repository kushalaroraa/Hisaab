import { currencyPrefix } from '../../utils/currency';
import React from 'react';
import { InvoiceLineItem } from '../../types';
import { Plus, Trash2, Calculator } from 'lucide-react';

interface LineItemsEditorProps {
  items: InvoiceLineItem[];
  currency?: string;
  onChange: (updatedItems: InvoiceLineItem[]) => void;
}

export const LineItemsEditor: React.FC<LineItemsEditorProps> = ({
  items,
  currency = 'INR',
  onChange,
}) => {
  const handleItemChange = (
    index: number,
    field: keyof InvoiceLineItem,
    value: string | number
  ) => {
    const updated = [...items];
    const current = { ...updated[index], [field]: value };

    // Auto-recalculate line total if quantity, unit_price, or discount changes
    if (field === 'quantity' || field === 'unit_price' || field === 'discount') {
      const q = Number(current.quantity) || 0;
      const p = Number(current.unit_price) || 0;
      const d = Number(current.discount) || 0;
      current.line_total = Math.max(0, Number((q * p - d).toFixed(2)));
    }

    updated[index] = current;
    onChange(updated);
  };

  const addItem = () => {
    const newItem: InvoiceLineItem = {
      item_name: 'New Item',
      quantity: 1,
      unit_price: 0,
      discount: 0,
      tax_rate: 18,
      tax_amount: 0,
      line_total: 0,
      confidence: 1.0,
    };
    onChange([...items, newItem]);
  };

  const removeItem = (index: number) => {
    const updated = items.filter((_, i) => i !== index);
    onChange(updated);
  };

  const currencySymbol = currencyPrefix(currency);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-semibold text-slate-800 flex items-center gap-1.5">
          <Calculator className="w-4 h-4 text-emerald-600" />
          Extracted Line Items ({items.length})
        </h4>
        <button
          type="button"
          onClick={addItem}
          className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 bg-emerald-50 hover:bg-emerald-100 px-2.5 py-1 rounded-md transition"
        >
          <Plus className="w-3.5 h-3.5" /> Add Row
        </button>
      </div>

      <div className="border border-slate-200 rounded-lg overflow-x-auto bg-white shadow-xs">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200 font-medium">
            <tr>
              <th className="py-2.5 px-3">Item Description</th>
              <th className="py-2.5 px-2 w-20">HSN</th>
              <th className="py-2.5 px-2 w-16 text-right">Qty</th>
              <th className="py-2.5 px-2 w-24 text-right">Rate ({currencySymbol})</th>
              <th className="py-2.5 px-2 w-20 text-right">Disc ({currencySymbol})</th>
              <th className="py-2.5 px-2 w-16 text-right">GST %</th>
              <th className="py-2.5 px-3 w-28 text-right">Total ({currencySymbol})</th>
              <th className="py-2.5 px-2 w-10 text-center"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((item, idx) => (
              <tr
                key={idx}
                className={`hover:bg-slate-50/70 ${
                  item.confidence !== undefined && item.confidence < 0.85 ? 'bg-amber-50/40' : ''
                }`}
              >
                <td className="py-2 px-3">
                  <input
                    type="text"
                    value={item.item_name}
                    onChange={(e) => handleItemChange(idx, 'item_name', e.target.value)}
                    className="w-full px-2 py-1 border border-slate-200 rounded text-xs focus:ring-1 focus:ring-emerald-500 focus:outline-none"
                  />
                  {item.confidence !== undefined && item.confidence < 0.85 && (
                    <span className="inline-block mt-1 text-[10px] font-semibold text-amber-700 bg-amber-100 px-1.5 py-0.5 rounded">
                      Low OCR confidence ({Math.round(item.confidence * 100)}%) — verify
                    </span>
                  )}
                </td>
                <td className="py-2 px-2">
                  <input
                    type="text"
                    value={item.hsn_code || ''}
                    onChange={(e) => handleItemChange(idx, 'hsn_code', e.target.value)}
                    placeholder="HSN"
                    className="w-full px-1.5 py-1 border border-slate-200 rounded text-xs focus:ring-1 focus:ring-emerald-500 focus:outline-none"
                  />
                </td>
                <td className="py-2 px-2">
                  <input
                    type="number"
                    step="any"
                    value={item.quantity}
                    onChange={(e) => handleItemChange(idx, 'quantity', parseFloat(e.target.value) || 0)}
                    className="w-full px-1.5 py-1 border border-slate-200 rounded text-xs text-right focus:ring-1 focus:ring-emerald-500 focus:outline-none"
                  />
                </td>
                <td className="py-2 px-2">
                  <input
                    type="number"
                    step="0.01"
                    value={item.unit_price}
                    onChange={(e) => handleItemChange(idx, 'unit_price', parseFloat(e.target.value) || 0)}
                    className="w-full px-1.5 py-1 border border-slate-200 rounded text-xs text-right focus:ring-1 focus:ring-emerald-500 focus:outline-none"
                  />
                </td>
                <td className="py-2 px-2">
                  <input
                    type="number"
                    step="0.01"
                    value={item.discount || 0}
                    onChange={(e) => handleItemChange(idx, 'discount', parseFloat(e.target.value) || 0)}
                    className="w-full px-1.5 py-1 border border-slate-200 rounded text-xs text-right focus:ring-1 focus:ring-emerald-500 focus:outline-none"
                  />
                </td>
                <td className="py-2 px-2">
                  <input
                    type="number"
                    step="any"
                    value={item.tax_rate ?? 18}
                    onChange={(e) => handleItemChange(idx, 'tax_rate', parseFloat(e.target.value) || 0)}
                    className="w-full px-1.5 py-1 border border-slate-200 rounded text-xs text-right focus:ring-1 focus:ring-emerald-500 focus:outline-none"
                  />
                </td>
                <td className="py-2 px-3">
                  <input
                    type="number"
                    step="0.01"
                    value={item.line_total}
                    onChange={(e) => handleItemChange(idx, 'line_total', parseFloat(e.target.value) || 0)}
                    className="w-full px-2 py-1 font-semibold border border-slate-200 rounded text-xs text-right focus:ring-1 focus:ring-emerald-500 focus:outline-none"
                  />
                </td>
                <td className="py-2 px-2 text-center">
                  <button
                    type="button"
                    onClick={() => removeItem(idx)}
                    className="p-1 text-slate-400 hover:text-rose-600 rounded transition"
                    title="Remove item"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr>
                <td colSpan={8} className="py-6 text-center text-slate-400 text-xs">
                  No line items extracted. Click "Add Row" to enter items manually.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
