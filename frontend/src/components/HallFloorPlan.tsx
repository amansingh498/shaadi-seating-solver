import React from 'react';
import { Flame, Wind, Accessibility, Crown, ArrowRight } from 'lucide-react';
import type { Guest, HallConfig, MovedGuestDiff, Table } from '../types';

interface HallFloorPlanProps {
  hall: HallConfig;
  tables: Table[];
  guests: Guest[];
  assignments: Record<string, string>;
  selectedTableId: string | null;
  onSelectTable: (tableId: string) => void;
  highlightedTableIds: Set<string>;
  movedDiff: MovedGuestDiff[];
  showDiffArrows: boolean;
}

const SCALE = 30; // 1 meter = 30 SVG units (28m x 18m -> 840 x 540)

function getTableStyle(zones: string[]) {
  const isWarm = zones.includes('warm');
  const isDraughty = zones.includes('draughty');
  const isAccessible = zones.includes('accessible');
  const isVip = zones.includes('vip');

  if (isDraughty) {
    return {
      fill: '#eff6ff',
      stroke: '#3b82f6',
      dash: '4 3',
      textColor: '#1e40af',
    };
  }
  if (isWarm && isAccessible) {
    return {
      fill: '#fef3c7',
      stroke: '#0d9488',
      dash: undefined,
      textColor: '#78350f',
    };
  }
  if (isWarm) {
    return {
      fill: '#ffedd5',
      stroke: '#ea580c',
      dash: undefined,
      textColor: '#9a3412',
    };
  }
  if (isAccessible) {
    return {
      fill: '#ccfbf1',
      stroke: '#0d9488',
      dash: undefined,
      textColor: '#115e59',
    };
  }
  if (isVip) {
    return {
      fill: '#fef9c3',
      stroke: '#ca8a04',
      dash: undefined,
      textColor: '#854d0e',
    };
  }
  return {
    fill: '#f5f5f4',
    stroke: '#78716c',
    dash: undefined,
    textColor: '#44403c',
  };
}

export const HallFloorPlan: React.FC<HallFloorPlanProps> = ({
  hall,
  tables,
  guests,
  assignments,
  selectedTableId,
  onSelectTable,
  highlightedTableIds,
  movedDiff,
  showDiffArrows,
}) => {
  const widthPx = (hall.width || 28) * SCALE;
  const heightPx = (hall.height || 18) * SCALE;

  const guestMap = React.useMemo(() => {
    const map = new Map<string, Guest>();
    for (const g of guests) map.set(g.id, g);
    return map;
  }, [guests]);

  const tableMap = React.useMemo(() => {
    const map = new Map<string, Table>();
    for (const t of tables) map.set(t.id, t);
    return map;
  }, [tables]);

  const guestsPerTable = React.useMemo(() => {
    const counts = new Map<string, { guests: Guest[]; seatSlots: number }>();
    for (const t of tables) counts.set(t.id, { guests: [], seatSlots: 0 });
    for (const [gid, tid] of Object.entries(assignments)) {
      const g = guestMap.get(gid);
      const entry = counts.get(tid);
      if (g && entry) {
        entry.guests.push(g);
        entry.seatSlots += g.wheelchair ? 2 : 1;
      }
    }
    return counts;
  }, [assignments, guestMap, tables]);

  const movedFromTables = React.useMemo(() => new Set(movedDiff.map((m) => m.from)), [movedDiff]);
  const movedToTables = React.useMemo(() => new Set(movedDiff.map((m) => m.to)), [movedDiff]);

  // Deduplicate table-to-table arrow pairs so parallel guest moves share one clean curved arrow
  const arrowEdges = React.useMemo(() => {
    if (!showDiffArrows || movedDiff.length === 0) return [];
    const grouped = new Map<string, { from: Table; to: Table; count: number }>();
    for (const m of movedDiff) {
      const fromT = tableMap.get(m.from);
      const toT = tableMap.get(m.to);
      if (!fromT || !toT || fromT.id === toT.id) continue;
      const key = `${fromT.id}->${toT.id}`;
      const existing = grouped.get(key);
      if (existing) {
        existing.count += 1;
      } else {
        grouped.set(key, { from: fromT, to: toT, count: 1 });
      }
    }
    return Array.from(grouped.values());
  }, [movedDiff, showDiffArrows, tableMap]);

  return (
    <div className="bg-white rounded-2xl border border-stone-200 shadow-sm overflow-hidden">
      <div className="px-4 py-3 border-b border-stone-100 flex flex-wrap items-center justify-between gap-3 bg-stone-50/70">
        <div>
          <h2 className="text-sm font-semibold text-stone-900">
            {hall.name || 'Winter Banquet Hall Floor Plan'}
          </h2>
          <p className="text-xs text-stone-500">
            Click any table to inspect seated guests, warm priority &amp; accessibility clearance
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs text-stone-700">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-orange-100 border-2 border-orange-600" />
            <Flame className="w-3.5 h-3.5 text-orange-600" /> Warm
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-teal-100 border-2 border-teal-600" />
            <Accessibility className="w-3.5 h-3.5 text-teal-600" /> Accessible
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-blue-50 border-2 border-dashed border-blue-500" />
            <Wind className="w-3.5 h-3.5 text-blue-600" /> Draughty
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-full bg-yellow-100 border-2 border-yellow-600" />
            <Crown className="w-3.5 h-3.5 text-yellow-600" /> VIP Front
          </span>
          {arrowEdges.length > 0 && (
            <span className="inline-flex items-center gap-1 text-rose-700 font-medium">
              <ArrowRight className="w-3.5 h-3.5" /> Moved Guests
            </span>
          )}
        </div>
      </div>

      <div className="p-3 bg-stone-50/40 overflow-x-auto">
        <svg
          viewBox={`0 0 ${widthPx} ${heightPx}`}
          className="w-full h-auto min-w-[640px] max-h-[560px] select-none"
          role="img"
          aria-label="Banquet hall seating floor plan"
        >
          <defs>
            <radialGradient id="heaterGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#fb923c" stopOpacity="0.32" />
              <stop offset="100%" stopColor="#fb923c" stopOpacity="0" />
            </radialGradient>
            <radialGradient id="draughtGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#60a5fa" stopOpacity="0.24" />
              <stop offset="100%" stopColor="#60a5fa" stopOpacity="0" />
            </radialGradient>
            <marker
              id="moveArrowHead"
              markerWidth="8"
              markerHeight="8"
              refX="6"
              refY="3"
              orient="auto"
            >
              <path d="M0,0 L0,6 L7,3 z" fill="#e11d48" />
            </marker>
          </defs>

          {/* Hall Floor Boundary */}
          <rect
            x={8}
            y={8}
            width={widthPx - 16}
            height={heightPx - 16}
            rx={16}
            fill="#fafaf9"
            stroke="#d6d3d1"
            strokeWidth={2}
          />

          {/* Central Wheelchair Aisles */}
          <rect x={285} y={85} width={44} height={heightPx - 115} rx={6} fill="#f0fdfa" opacity={0.85} />
          <rect x={510} y={85} width={44} height={heightPx - 115} rx={6} fill="#f0fdfa" opacity={0.85} />
          <text x={307} y={heightPx - 20} textAnchor="middle" fontSize={9} fill="#0f766e" fontWeight={600}>
            AISLE
          </text>
          <text x={532} y={heightPx - 20} textAnchor="middle" fontSize={9} fill="#0f766e" fontWeight={600}>
            AISLE
          </text>

          {/* Radiant Heater Halos & Markers */}
          {(hall.heaters || []).map((h, idx) => {
            const hx = h.x * SCALE;
            const hy = h.y * SCALE;
            return (
              <g key={h.id || idx}>
                <circle cx={hx} cy={hy} r={95} fill="url(#heaterGlow)" />
                <circle cx={hx} cy={hy} r={13} fill="#fff7ed" stroke="#ea580c" strokeWidth={1.5} />
                <text x={hx} y={hy + 4} textAnchor="middle" fontSize={12}>
                  🔥
                </text>
                <text x={hx} y={hy - 18} textAnchor="middle" fontSize={9} fontWeight={600} fill="#9a3412">
                  {h.label}
                </text>
              </g>
            );
          })}

          {/* Winter Entrance Doors / Draught Zones */}
          {(hall.doors || []).map((d, idx) => {
            const dx = d.x * SCALE;
            const dy = d.y * SCALE;
            return (
              <g key={d.id || idx}>
                <circle cx={dx} cy={dy} r={90} fill="url(#draughtGlow)" />
                <rect
                  x={dx - 13}
                  y={dy - 11}
                  width={26}
                  height={22}
                  rx={5}
                  fill="#eff6ff"
                  stroke="#2563eb"
                  strokeWidth={1.5}
                />
                <text x={dx} y={dy + 4} textAnchor="middle" fontSize={11}>
                  🌬️
                </text>
                <text
                  x={dx > widthPx / 2 ? dx - 18 : dx + 18}
                  y={dy + 4}
                  textAnchor={dx > widthPx / 2 ? 'end' : 'start'}
                  fontSize={9}
                  fontWeight={600}
                  fill="#1d4ed8"
                >
                  {d.label}
                </text>
              </g>
            );
          })}

          {/* Mandap / Stage */}
          {hall.stage && (
            <g>
              <rect
                x={hall.stage.x * SCALE - 120}
                y={18}
                width={240}
                height={42}
                rx={10}
                fill="#7c2d12"
                stroke="#f59e0b"
                strokeWidth={2}
              />
              <text
                x={hall.stage.x * SCALE}
                y={43}
                textAnchor="middle"
                fontSize={12}
                fontWeight={700}
                fill="#fef3c7"
              >
                ✨ {hall.stage.label || 'Mandap / Stage'} ✨
              </text>
            </g>
          )}

          {/* Tables */}
          {tables.map((t) => {
            const cx = t.x * SCALE;
            const cy = t.y * SCALE;
            const style = getTableStyle(t.zones);
            const usage = guestsPerTable.get(t.id) || { guests: [], seatSlots: 0 };
            const isSelected = selectedTableId === t.id;
            const isHighlighted = highlightedTableIds.has(t.id);
            const isMovedInvolved = showDiffArrows && (movedFromTables.has(t.id) || movedToTables.has(t.id));
            const hasWheelchair = usage.guests.some((g) => g.wheelchair);
            const hasSenior = usage.guests.some((g) => g.age_band === 'senior');

            return (
              <g
                key={t.id}
                transform={`translate(${cx}, ${cy})`}
                onClick={() => onSelectTable(t.id)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onSelectTable(t.id);
                  }
                }}
                tabIndex={0}
                role="button"
                aria-label={`Table ${t.label}, ${usage.guests.length} guests, ${usage.seatSlots} of ${t.capacity} seats, zones ${t.zones.join(', ') || 'standard'}`}
                className="cursor-pointer outline-none group"
              >
                {(isSelected || isHighlighted) && (
                  <circle
                    r={28}
                    fill="none"
                    stroke={isHighlighted ? '#e11d48' : '#1c1917'}
                    strokeWidth={2.5}
                    strokeDasharray={isHighlighted ? '4 2' : undefined}
                  />
                )}
                {isMovedInvolved && !isHighlighted && (
                  <circle r={26} fill="none" stroke="#f43f5e" strokeWidth={2} opacity={0.8} />
                )}

                <circle
                  r={21}
                  fill={style.fill}
                  stroke={style.stroke}
                  strokeWidth={isSelected ? 3 : 2}
                  strokeDasharray={style.dash}
                />

                <text
                  y={-2}
                  textAnchor="middle"
                  fontSize={10}
                  fontWeight={700}
                  fill={style.textColor}
                >
                  {t.label}
                </text>
                <text
                  y={10}
                  textAnchor="middle"
                  fontSize={8.5}
                  fontWeight={600}
                  fill={usage.seatSlots > t.capacity ? '#dc2626' : '#57534e'}
                >
                  {Object.keys(assignments).length > 0 ? `${usage.seatSlots}/${t.capacity}` : `cap ${t.capacity}`}
                </text>

                {/* Micro indicators for wheelchair / senior presence */}
                {hasWheelchair && (
                  <g transform="translate(15, -15)">
                    <circle r={7} fill="#0d9488" />
                    <text y={3} textAnchor="middle" fontSize={8} fill="#ffffff">
                      ♿
                    </text>
                  </g>
                )}
                {hasSenior && !hasWheelchair && (
                  <g transform="translate(15, -15)">
                    <circle r={6.5} fill="#ea580c" />
                    <text y={2.5} textAnchor="middle" fontSize={7.5} fill="#ffffff" fontWeight={700}>
                      S
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Late RSVP Diff Arrows */}
          {arrowEdges.map((edge, idx) => {
            const x1 = edge.from.x * SCALE;
            const y1 = edge.from.y * SCALE;
            const x2 = edge.to.x * SCALE;
            const y2 = edge.to.y * SCALE;
            const mx = (x1 + x2) / 2;
            const my = (y1 + y2) / 2 - 26;
            return (
              <g key={idx} className="pointer-events-none">
                <path
                  d={`M ${x1} ${y1} Q ${mx} ${my} ${x2} ${y2}`}
                  fill="none"
                  stroke="#e11d48"
                  strokeWidth={2.2}
                  strokeDasharray="5 3"
                  markerEnd="url(#moveArrowHead)"
                />
                <circle cx={mx} cy={my + 12} r={8} fill="#e11d48" />
                <text x={mx} y={my + 15} textAnchor="middle" fontSize={8.5} fontWeight={700} fill="#ffffff">
                  {edge.count}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};
