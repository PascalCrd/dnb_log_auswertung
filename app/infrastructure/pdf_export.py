import io
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

from app.infrastructure.repository import AnalyticsRepository


class PDFExporter:
    def __init__(self, repository: AnalyticsRepository):
        self.repository = repository
        self.styles = getSampleStyleSheet()
        self._setup_styles()

    def _setup_styles(self):
        self.styles.add(ParagraphStyle(
            name='CenterTitle',
            parent=self.styles['Title'],
            alignment=1,
            fontSize=24,
            spaceAfter=20
        ))
        self.styles.add(ParagraphStyle(
            name='CenterSubtitle',
            parent=self.styles['Heading2'],
            alignment=1,
            fontSize=18,
            textColor=colors.grey,
            spaceAfter=50
        ))
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceBefore=15,
            spaceAfter=10,
            color=colors.navy
        ))

    def _create_bar_chart(self, data):
        """Creates a horizontal bar chart of Top 10 services."""
        if not data:
            return None
            
        service_totals = {}
        for d in data:
            name = d.get('dienst_name', 'Unknown')
            service_totals[name] = service_totals.get(name, 0) + d.get('req_total', 0)
            
        sorted_services = sorted(service_totals.items(), key=lambda x: x[1], reverse=True)[:10]
        if not sorted_services:
            return None
            
        names = [s[0] for s in sorted_services][::-1]
        counts = [s[1] for s in sorted_services][::-1]
        
        plt.figure(figsize=(10, 5))
        plt.barh(names, counts, color='#2563eb')
        plt.title('Top 10 Dienste nach Anfragen')
        plt.xlabel('Anfragen')
        plt.tight_layout()
        
        img_data = io.BytesIO()
        plt.savefig(img_data, format='png', dpi=150)
        plt.close()
        img_data.seek(0)
        return img_data

    def _create_donut_chart(self, data):
        """Creates a donut chart of Normal / Bots / KI shares."""
        if not data:
            return None
            
        total_req = 0
        total_bot = 0
        total_ki = 0
        
        for d in data:
            total_req += d.get('req_total', 0)
            total_bot += d.get('req_bot', 0)
            total_ki += d.get('req_ki', 0)
            
        if total_req == 0:
            return None
            
        normal = total_req - total_bot
        reg_bot = total_bot - total_ki
        ki = total_ki
        
        labels = ['Normal', 'Bots', 'KI']
        sizes = [normal, reg_bot, ki]
        colors_list = ['#2563eb', '#f87171', '#fbbf24']
        
        # Filter out zero sizes
        filtered = [(l, s, c) for l, s, c in zip(labels, sizes, colors_list) if s > 0]
        if not filtered:
            return None
        
        labels, sizes, colors_list = zip(*filtered)
        
        plt.figure(figsize=(6, 6))
        plt.pie(sizes, labels=labels, colors=colors_list, autopct='%1.1f%%', startangle=90, pctdistance=0.85)
        # draw circle
        centre_circle = plt.Circle((0,0), 0.70, fc='white')
        fig = plt.gcf()
        fig.gca().add_artist(centre_circle)
        
        plt.axis('equal')
        plt.title('Anteile am Gesamtvolumen')
        plt.tight_layout()
        
        img_data = io.BytesIO()
        plt.savefig(img_data, format='png', dpi=150)
        plt.close()
        img_data.seek(0)
        return img_data

    def generate(self, filters: dict, output_path: str | Path):
        doc = SimpleDocTemplate(str(output_path), pagesize=A4, rightMargin=2*cm, leftMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
        elements = []

        # Cover Page
        elements.append(Spacer(1, 5*cm))
        elements.append(Paragraph("DNB Log Auswertung", self.styles['CenterTitle']))
        elements.append(Paragraph("Auswertungsbericht", self.styles['CenterSubtitle']))
        
        date_from = filters.get('date_from') or 'Anfang'
        date_to = filters.get('date_to') or 'Heute'
        elements.append(Spacer(1, 2*cm))
        elements.append(Paragraph(f"Zeitraum: {date_from} bis {date_to}", self.styles['Normal']))
        elements.append(Paragraph(f"Erstellt am: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}", self.styles['Normal']))
        
        elements.append(PageBreak())

        # Section 1: Übersicht
        elements.append(Paragraph("Abschnitt 1: Übersicht", self.styles['SectionHeader']))
        
        service_rows = self.repository.query_service_ranking({**filters, 'limit': 1000})
        
        # Table: Top Services
        if service_rows:
            table_data = [['Dienst', 'Anfragen', 'Bots', 'KI', 'Intern', 'Bytes']]
            # Aggregate by service across all periods in filters
            agg = {}
            for r in service_rows:
                name = r['dienst_name']
                if name not in agg:
                    agg[name] = {'req': 0, 'bot': 0, 'ki': 0, 'int': 0, 'bytes': 0}
                agg[name]['req'] += r['req_total']
                agg[name]['bot'] += r['req_bot']
                agg[name]['ki'] += r['req_ki']
                agg[name]['int'] += r['req_internal']
                agg[name]['bytes'] += r['bytes_total']
            
            sorted_agg = sorted(agg.items(), key=lambda x: x[1]['req'], reverse=True)[:15]
            for name, vals in sorted_agg:
                table_data.append([
                    name, 
                    f"{vals['req']:,}".replace(',', '.'),
                    f"{vals['bot']:,}".replace(',', '.'),
                    f"{vals['ki']:,}".replace(',', '.'),
                    f"{vals['int']:,}".replace(',', '.'),
                    f"{vals['bytes']:,}".replace(',', '.')
                ])
            
            t = Table(table_data, colWidths=[5*cm, 2.5*cm, 2*cm, 2*cm, 2*cm, 3.5*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.whitesmoke),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
            ]))
            elements.append(t)
            elements.append(Spacer(1, 1*cm))
            
            # Bar Chart
            bar_img = self._create_bar_chart(service_rows)
            if bar_img:
                elements.append(Image(bar_img, width=16*cm, height=8*cm))
                elements.append(Spacer(1, 1*cm))
                
            # Donut Chart
            donut_img = self._create_donut_chart(service_rows)
            if donut_img:
                elements.append(Image(donut_img, width=10*cm, height=10*cm))
        else:
            elements.append(Paragraph("Keine Daten für diesen Zeitraum gefunden.", self.styles['Normal']))

        elements.append(PageBreak())

        # Section 2: Lastspitzen
        elements.append(Paragraph("Abschnitt 2: Lastspitzen", self.styles['SectionHeader']))
        load_peaks = self.repository.query_load_peaks(filters)
        if load_peaks:
            table_data = [['Dienst', 'Datum', 'Stunde', 'Anfragen', 'Peak RPS']]
            for r in load_peaks[:20]: # Show top 20
                table_data.append([
                    r['dienst'], r['source_date'], r['stunde'],
                    f"{r['req_count']:,}".replace(',', '.'),
                    f"{r['peak_rps']:,}".replace(',', '.')
                ])
            t = Table(table_data, colWidths=[6*cm, 3*cm, 2*cm, 3*cm, 3*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('ALIGN', (3, 0), (4, -1), 'RIGHT'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
            ]))
            elements.append(t)
        else:
            elements.append(Paragraph("Keine Daten vorhanden.", self.styles['Normal']))

        # Section 3: Durchschnitt pro Minute
        elements.append(Paragraph("Abschnitt 3: Durchschnitt pro Minute", self.styles['SectionHeader']))
        avg_data = self.repository.query_avg_per_minute(filters)
        if avg_data:
            table_data = [['Dienst', 'Tag', 'Anfragen', 'Aktive h', 'Ø/Min']]
            for r in avg_data[:20]:
                table_data.append([
                    r['dienst'], r['tag'], 
                    f"{r['req_total']:,}".replace(',', '.'),
                    str(r['aktive_stunden']),
                    f"{r['avg_per_minute']:,}".replace(',', '.')
                ])
            t = Table(table_data, colWidths=[6*cm, 3*cm, 3*cm, 2*cm, 3*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('ALIGN', (2, 0), (4, -1), 'RIGHT'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
            ]))
            elements.append(t)
        else:
            elements.append(Paragraph("Keine Daten vorhanden.", self.styles['Normal']))

        # Section 4: Anfrager
        elements.append(Paragraph("Abschnitt 4: Anfrager", self.styles['SectionHeader']))
        req_summary = self.repository.query_requester_summary({**filters, 'limit': 1000})
        if req_summary:
            # Aggregate by group and type
            agg = {}
            for r in req_summary:
                k = (r['requester_group'], r['requester_type'])
                agg[k] = agg.get(k, 0) + r['req_total']
            
            sorted_req = sorted(agg.items(), key=lambda x: x[1], reverse=True)[:20]
            table_data = [['Anfrager-Gruppe', 'Typ', 'Anfragen']]
            for (group, rtype), count in sorted_req:
                table_data.append([group, rtype, f"{count:,}".replace(',', '.')])
            
            t = Table(table_data, colWidths=[8*cm, 5*cm, 4*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
            ]))
            elements.append(t)
        else:
            elements.append(Paragraph("Keine Daten vorhanden.", self.styles['Normal']))

        doc.build(elements)
        return output_path
