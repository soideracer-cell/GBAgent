// Loaded only by the local GBA adventure fork, after the existing owner gate.
import { readFileSync, readdirSync, lstatSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { projectKeyFromCwd } from '../../shared/types.js';

const root = fileURLToPath(new URL('../../../../../', import.meta.url));
const labels = new Map([['goal','目标'],['plan','计划'],['promise','承诺'],
                        ['task','待办'],['review','复盘']]);

export function gameBrief(project, visibility) {
    if (!project || project !== projectKeyFromCwd(root) || !visibility.includes('desktop-private'))
        return '';
    try {
        const data = join(root,'data');
        if (!lstatSync(data).isDirectory()) return '';
        const games = readdirSync(data,{withFileTypes:true})
            .filter(e => e.isDirectory() && /^[a-f0-9]{64}$/.test(e.name));
        if (games.length !== 1) return '';
        const path = join(data,games[0].name,'adventure-brief.json');
        const stat = lstatSync(path);
        if (!stat.isFile() || stat.size > 4096) return '';
        const record = JSON.parse(readFileSync(path,'utf8'));
        if (record.version !== 1 || !Array.isArray(record.items)) return '';
        const items = new Map(record.items);
        // Rendered by the normal fenced, defanged, token-budgeted recall path.
        return Array.from(labels, ([key,label]) => {
            const value = items.get(key);
            return typeof value === 'string' ? label + '：' + value.slice(0,40) : '';
        }).filter(Boolean).join('。');
    } catch {
        return '';
    }
}
