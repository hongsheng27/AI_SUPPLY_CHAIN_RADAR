"""The supply-chain graph, written by hand, and the command that stores it.

    .venv/bin/python -m backend.scripts.seed_supply_chain_graph

Adds what is missing and brings the types of existing links up to date. It never
deletes. What belongs in the lists is in docs/graph-seeding-guideline.md.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.models.company import Company
from backend.app.models.company_node_exposure import CompanyNodeExposure
from backend.app.models.supply_chain_node import SupplyChainNode
from backend.app.models.supply_chain_node_relation import SupplyChainNodeRelation
from backend.app.schemas.workspace import RelationType

COMPANIES = [
    {
        "ticker": "2330",
        "exchange": "TWSE",
        "name": "TSMC",
        "name_en": "Taiwan Semiconductor Manufacturing Company",
        "country": "Taiwan",
        "industry": "Semiconductors",
        "description": "Leading foundry with advanced node and advanced packaging exposure.",
        "website": "https://www.tsmc.com",
    },
    {
        "ticker": "3711",
        "exchange": "TWSE",
        "name": "ASE",
        "name_en": "ASE Technology Holding",
        "country": "Taiwan",
        "industry": "Semiconductor Packaging and Testing",
        "description": "OSAT company exposed to advanced packaging demand.",
        "website": "https://www.aseglobal.com",
    },
    {
        "ticker": "3037",
        "exchange": "TWSE",
        "name": "欣興",
        "name_en": "Unimicron Technology",
        "country": "Taiwan",
        "industry": "PCB and IC Substrate",
        "description": "PCB and substrate supplier with ABF substrate exposure.",
        "website": "https://www.unimicron.com",
    },
    {
        "ticker": "2368",
        "exchange": "TWSE",
        "name": "Gold Circuit",
        "name_en": "Gold Circuit Electronics",
        "country": "Taiwan",
        "industry": "PCB",
        "description": "PCB supplier exposed to AI server demand.",
        "website": "https://www.gce.com.tw",
    },
    {
        "ticker": "3044",
        "exchange": "TWSE",
        "name": "Tripod",
        "name_en": "Tripod Technology",
        "country": "Taiwan",
        "industry": "PCB",
        "description": "PCB manufacturer with exposure to electronics and server supply chains.",
        "website": "https://www.tripod-tech.com",
    },
    {
        "ticker": "2383",
        "exchange": "TWSE",
        "name": "Elite Material",
        "name_en": "Elite Material",
        "country": "Taiwan",
        "industry": "CCL",
        "description": "Copper-clad laminate supplier exposed to high-end PCB demand.",
        "website": "https://www.emctw.com",
    },
    {
        "ticker": "6669",
        "exchange": "TWSE",
        "name": "Wiwynn",
        "name_en": "Wiwynn",
        "country": "Taiwan",
        "industry": "AI Server ODM",
        "description": "Cloud and AI server ODM exposed to hyperscaler infrastructure demand.",
        "website": "https://www.wiwynn.com",
    },
    {
        "ticker": "2382",
        "exchange": "TWSE",
        "name": "Quanta",
        "name_en": "Quanta Computer",
        "country": "Taiwan",
        "industry": "Server ODM",
        "description": "ODM company with AI server exposure.",
        "website": "https://www.quantatw.com",
    },
    {
        "ticker": "2308",
        "exchange": "TWSE",
        "name": "Delta",
        "name_en": "Delta Electronics",
        "country": "Taiwan",
        "industry": "Power and Thermal Management",
        "description": "Power and thermal management supplier exposed to data center demand.",
        "website": "https://www.deltaww.com",
    },
    # Added for the first article, on 2493. Other names of a company go in
    # seed_company_aliases.
    {
        "ticker": "2493",
        "exchange": "TWSE",
        "name": "揚博",
        "name_en": "Yang Po",
        "country": "Taiwan",
        "industry": "PCB and substrate wet process equipment",
        "description": "Wet process equipment supplier for PCB and substrate manufacturing.",
        "website": None,
    },
    {
        "ticker": "300476",
        "exchange": "SZSE",
        "name": "勝宏",
        "name_en": "Victory Giant Technology",
        "country": "China",
        "industry": "PCB",
        "description": "PCB manufacturer mentioned as expanding AI server board capacity.",
        "website": None,
    },
    {
        "ticker": "603228",
        "exchange": "SSE",
        "name": "景旺",
        "name_en": "Kinwong Electronic",
        "country": "China",
        "industry": "PCB",
        "description": "PCB manufacturer mentioned as expanding capital expenditure.",
        "website": None,
    },
    {
        "ticker": "002916",
        "exchange": "SZSE",
        "name": "深南電路",
        "name_en": "Shennan Circuits",
        "country": "China",
        "industry": "PCB and IC substrate",
        "description": "PCB and substrate manufacturer mentioned as expanding capital expenditure.",
        "website": None,
    },
    {
        "ticker": "4958",
        "exchange": "TWSE",
        "name": "臻鼎-KY",
        "name_en": "Zhen Ding Technology",
        "country": "Taiwan",
        "industry": "PCB and IC substrate",
        "description": "PCB and substrate manufacturer with AI server board and ABF substrate exposure.",
        "website": None,
    },
    {
        "ticker": "2313",
        "exchange": "TWSE",
        "name": "華通",
        "name_en": "Compeq Manufacturing",
        "country": "Taiwan",
        "industry": "PCB",
        "description": "PCB manufacturer mentioned among Yang Po wet process equipment customers.",
        "website": None,
    },
    {
        "ticker": "4062",
        "exchange": "TSE",
        "name": "Ibiden",
        "name_en": "Ibiden",
        "country": "Japan",
        "industry": "IC substrate",
        "description": "ABF substrate supplier exposed to AI chip substrate demand.",
        "website": None,
    },
    {
        "ticker": "8046",
        "exchange": "TWSE",
        "name": "南電",
        "name_en": "Nan Ya PCB",
        "country": "Taiwan",
        "industry": "IC substrate and PCB",
        "description": "IC substrate and PCB supplier exposed to ABF substrate demand.",
        "website": None,
    },
    {
        "ticker": "3189",
        "exchange": "TWSE",
        "name": "景碩",
        "name_en": "Kinsus Interconnect Technology",
        "country": "Taiwan",
        "industry": "IC substrate",
        "description": "IC substrate supplier exposed to ABF substrate demand.",
        "website": None,
    },
    # Found in the first 20 documents.
    {
        "ticker": "QCOM",
        "exchange": "NASDAQ",
        "name": "Qualcomm",
        "name_en": "Qualcomm Incorporated",
        "country": "United States",
        "industry": "Semiconductors",
        "description": "Semiconductor company spanning mobile, connectivity, and data-center compute products.",
        "website": "https://www.qualcomm.com",
    },
    {
        "ticker": "005930",
        "exchange": "KRX",
        "name": "Samsung",
        "name_en": "Samsung Electronics Co., Ltd.",
        "country": "South Korea",
        "industry": "Semiconductors and Electronics",
        "description": "Electronics and semiconductor manufacturer with memory and foundry exposure.",
        "website": "https://www.samsung.com",
    },
    {
        "ticker": "000660",
        "exchange": "KRX",
        "name": "SK Hynix",
        "name_en": "SK hynix Inc.",
        "country": "South Korea",
        "industry": "Memory Semiconductors",
        "description": "Memory manufacturer with DRAM, NAND, and HBM exposure.",
        "website": "https://www.skhynix.com",
    },
    {
        "ticker": "AMD",
        "exchange": "NASDAQ",
        "name": "AMD",
        "name_en": "Advanced Micro Devices, Inc.",
        "country": "United States",
        "industry": "Semiconductors",
        "description": "Compute semiconductor company supplying CPUs, GPUs, and AI accelerators.",
        "website": "https://www.amd.com",
    },
    {
        "ticker": "TSLA",
        "exchange": "NASDAQ",
        "name": "Tesla",
        "name_en": "Tesla, Inc.",
        "country": "United States",
        "industry": "Automotive and Energy",
        "description": "Electric vehicle, energy, and AI infrastructure company.",
        "website": "https://www.tesla.com",
    },
    {
        "ticker": "2303",
        "exchange": "TWSE",
        "name": "聯電",
        "name_en": "United Microelectronics Corporation",
        "country": "Taiwan",
        "industry": "Semiconductor Foundry",
        "description": "Semiconductor foundry focused on specialty and mature process technologies.",
        "website": "https://www.umc.com",
    },
    {
        "ticker": "AXTI",
        "exchange": "NASDAQ",
        "name": "AXT",
        "name_en": "AXT, Inc.",
        "country": "United States",
        "industry": "Compound Semiconductor Materials",
        "description": "Manufacturer of indium phosphide, gallium arsenide, and germanium substrate wafers.",
        "website": "https://www.axt.com",
    },
    {
        "ticker": "2327",
        "exchange": "TWSE",
        "name": "國巨",
        "name_en": "YAGEO Corporation",
        "country": "Taiwan",
        "industry": "Passive Components",
        "description": "Passive component manufacturer supplying resistors, capacitors, and inductors.",
        "website": "https://www.yageo.com",
    },
    {
        "ticker": "2467",
        "exchange": "TWSE",
        "name": "志聖",
        "name_en": "C Sun Manufacturing Ltd.",
        "country": "Taiwan",
        "industry": "Semiconductor and PCB Equipment",
        "description": "Process equipment supplier serving advanced packaging, PCB, and substrate production.",
        "website": "https://www.csun.com.tw",
    },
    {
        "ticker": "3533",
        "exchange": "TWSE",
        "name": "嘉澤",
        "name_en": "LOTES Co., Ltd.",
        "country": "Taiwan",
        "industry": "Electronic Connectors",
        "description": "Connector and socket supplier with server and computing exposure.",
        "website": "https://www.lotes.cc",
    },
    {
        "ticker": "2379",
        "exchange": "TWSE",
        "name": "瑞昱",
        "name_en": "Realtek Semiconductor Corp.",
        "country": "Taiwan",
        "industry": "Semiconductors",
        "description": "Fabless semiconductor company supplying networking and connectivity ICs.",
        "website": "https://www.realtek.com",
    },
    {
        "ticker": "2441",
        "exchange": "TWSE",
        "name": "超豐",
        "name_en": "Greatek Electronics Inc.",
        "country": "Taiwan",
        "industry": "Semiconductor Packaging and Testing",
        "description": "Semiconductor packaging and testing service provider.",
        "website": "https://www.greatek.com.tw",
    },
    {
        "ticker": "6239",
        "exchange": "TWSE",
        "name": "力成",
        "name_en": "Powertech Technology Inc.",
        "country": "Taiwan",
        "industry": "Semiconductor Packaging and Testing",
        "description": "Semiconductor packaging and testing provider with memory exposure.",
        "website": "https://www.pti.com.tw",
    },
    {
        "ticker": "2337",
        "exchange": "TWSE",
        "name": "旺宏",
        "name_en": "Macronix International Co., Ltd.",
        "country": "Taiwan",
        "industry": "Memory Semiconductors",
        "description": "Non-volatile memory manufacturer supplying NOR and NAND flash products.",
        "website": "https://www.macronix.com",
    },
    {
        "ticker": "7853",
        "exchange": "TPEX_EMERGING",
        "name": "政美應用",
        "name_en": "Cheng Mei Instrument Technology Co., Ltd.",
        "country": "Taiwan",
        "industry": "Inspection and Metrology Equipment",
        "description": "Inspection and metrology equipment supplier serving advanced packaging applications.",
        "website": "https://www.cmi-tw.com",
    },
    {
        "ticker": "AAPL",
        "exchange": "NASDAQ",
        "name": "Apple",
        "name_en": "Apple Inc.",
        "country": "United States",
        "industry": "Consumer Electronics",
        "description": "Consumer electronics and computing company with a global semiconductor supply chain.",
        "website": "https://www.apple.com",
    },
    {
        "ticker": "3105",
        "exchange": "TPEX",
        "name": "穩懋",
        "name_en": "WIN Semiconductors Corp.",
        "country": "Taiwan",
        "industry": "Compound Semiconductor Foundry",
        "description": "Compound semiconductor foundry serving radio-frequency and optical applications.",
        "website": "https://www.winfoundry.com",
    },
    {
        "ticker": "6937",
        "exchange": "TWSE",
        "name": "天虹",
        "name_en": "Skytech Inc.",
        "country": "Taiwan",
        "industry": "Semiconductor Equipment",
        "description": "Semiconductor process equipment and component supplier.",
        "website": "https://www.skytech.com.tw",
    },
    {
        "ticker": "3693",
        "exchange": "TPEX",
        "name": "營邦",
        "name_en": "AIC Inc.",
        "country": "Taiwan",
        "industry": "Server and Storage Systems",
        "description": "Server and storage platform supplier with AI infrastructure exposure.",
        "website": "https://www.aicipc.com",
    },
    {
        "ticker": "3017",
        "exchange": "TWSE",
        "name": "奇鋐",
        "name_en": "Asia Vital Components Co., Ltd.",
        "country": "Taiwan",
        "industry": "Thermal Management",
        "description": "Thermal management supplier serving computing and data-center systems.",
        "website": "https://www.avc.co",
    },
    {
        "ticker": "2351",
        "exchange": "TWSE",
        "name": "順德",
        "name_en": "SDI Corporation",
        "country": "Taiwan",
        "industry": "Semiconductor Lead Frames",
        "description": "Lead-frame and metal component supplier serving semiconductor and automotive applications.",
        "website": "https://www.sdi.com.tw",
    },
    {
        "ticker": "8261",
        "exchange": "TWSE",
        "name": "富鼎",
        "name_en": "Advanced Power Electronics Corp.",
        "country": "Taiwan",
        "industry": "Power Semiconductors",
        "description": "Power semiconductor company supplying MOSFET and power IC products.",
        "website": "https://www.a-power.com.tw",
    },
    {
        "ticker": "3026",
        "exchange": "TWSE",
        "name": "禾伸堂",
        "name_en": "Holy Stone Enterprise Co., Ltd.",
        "country": "Taiwan",
        "industry": "Passive Components",
        "description": "Passive component supplier with ceramic capacitor exposure.",
        "website": "https://www.holystone.com.tw",
    },
    {
        "ticker": "2408",
        "exchange": "TWSE",
        "name": "南亞科",
        "name_en": "Nanya Technology Corporation",
        "country": "Taiwan",
        "industry": "Memory Semiconductors",
        "description": "DRAM manufacturer serving computing and electronics markets.",
        "website": "https://www.nanya.com",
    },
    # Checked against the exchange or the company's own site.
    # Industry and description remain null until their business classification is
    # reviewed separately from canonical identity.
    {
        "ticker": "INTC",
        "exchange": "NASDAQ",
        "name": "Intel",
        "name_en": "Intel Corporation",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.intel.com",
    },
    {
        "ticker": "ASML",
        "exchange": "NASDAQ",
        "name": "ASML",
        "name_en": "ASML Holding N.V.",
        "country": "Netherlands",
        "industry": None,
        "description": None,
        "website": "https://www.asml.com",
    },
    {
        "ticker": "MU",
        "exchange": "NASDAQ",
        "name": "Micron",
        "name_en": "Micron Technology, Inc.",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.micron.com",
    },
    {
        "ticker": "NVDA",
        "exchange": "NASDAQ",
        "name": "NVIDIA",
        "name_en": "NVIDIA Corporation",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.nvidia.com",
    },
    {
        "ticker": "2404",
        "exchange": "TWSE",
        "name": "漢唐",
        "name_en": "United Integrated Services Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.uisco.com.tw",
    },
    {
        "ticker": "AVGO",
        "exchange": "NASDAQ",
        "name": "Broadcom",
        "name_en": "Broadcom Inc.",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.broadcom.com",
    },
    {
        "ticker": "LITE",
        "exchange": "NASDAQ",
        "name": "Lumentum",
        "name_en": "Lumentum Holdings Inc.",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.lumentum.com",
    },
    {
        "ticker": "META",
        "exchange": "NASDAQ",
        "name": "Meta",
        "name_en": "Meta Platforms, Inc.",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://about.meta.com",
    },
    {
        "ticker": "5425",
        "exchange": "TPEX",
        "name": "台半",
        "name_en": "Taiwan Semiconductor Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.taiwansemi.com",
    },
    {
        "ticker": "3675",
        "exchange": "TPEX",
        "name": "德微",
        "name_en": "Eris Technology Corporation",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.eris.com.tw",
    },
    {
        "ticker": "4931",
        "exchange": "TPEX",
        "name": "新盛力",
        "name_en": "STL Technology Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.stl-tech.com",
    },
    {
        "ticker": "6257",
        "exchange": "TWSE",
        "name": "矽格",
        "name_en": "Sigurd Microelectronics Corporation",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.sigurd.com.tw",
    },
    {
        "ticker": "2472",
        "exchange": "TWSE",
        "name": "立隆電",
        "name_en": "Lelon Electronics Corp.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.lelon.com.tw",
    },
    {
        "ticker": "8027",
        "exchange": "TPEX",
        "name": "鈦昇",
        "name_en": "E&R Engineering Corporation",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.enr.com.tw",
    },
    {
        "ticker": "2454",
        "exchange": "TWSE",
        "name": "MediaTek",
        "name_en": "MediaTek Inc.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.mediatek.com",
    },
    {
        "ticker": "MSFT",
        "exchange": "NASDAQ",
        "name": "Microsoft",
        "name_en": "Microsoft Corporation",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.microsoft.com",
    },
    {
        "ticker": "2455",
        "exchange": "TWSE",
        "name": "全新",
        "name_en": "Visual Photonics Epitaxy Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.vpec.com.tw",
    },
    {
        "ticker": "6719",
        "exchange": "TWSE",
        "name": "力智",
        "name_en": "uPI Semiconductor Corp.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.upi-semi.com",
    },
    {
        "ticker": "3680",
        "exchange": "TPEX",
        "name": "家登",
        "name_en": "Gudeng Precision Industrial Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.gudeng.com",
    },
    {
        "ticker": "8042",
        "exchange": "TPEX",
        "name": "金山電",
        "name_en": "Taiwan Chinsan Electronic Industrial Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.chinsan.com",
    },
    {
        "ticker": "6449",
        "exchange": "TWSE",
        "name": "鈺邦",
        "name_en": "APAQ Technology Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.apaq.com.tw",
    },
    {
        "ticker": "AMZN",
        "exchange": "NASDAQ",
        "name": "Amazon",
        "name_en": "Amazon.com, Inc.",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.amazon.com",
    },
    {
        "ticker": None,
        "exchange": None,
        "name": "Anthropic",
        "name_en": "Anthropic, PBC",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.anthropic.com",
    },
    {
        "ticker": "ATS",
        "exchange": "VSE",
        "name": "AT&S",
        "name_en": "AT&S Austria Technologie & Systemtechnik AG",
        "country": "Austria",
        "industry": None,
        "description": None,
        "website": "https://www.ats.net",
    },
    {
        "ticker": "COHR",
        "exchange": "NYSE",
        "name": "Coherent",
        "name_en": "Coherent Corp.",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.coherent.com",
    },
    {
        "ticker": "IFX",
        "exchange": "FSE",
        "name": "Infineon",
        "name_en": "Infineon Technologies AG",
        "country": "Germany",
        "industry": None,
        "description": None,
        "website": "https://www.infineon.com",
    },
    {
        "ticker": "6981",
        "exchange": "TSE",
        "name": "Murata",
        "name_en": "Murata Manufacturing Co., Ltd.",
        "country": "Japan",
        "industry": None,
        "description": None,
        "website": "https://www.murata.com",
    },
    {
        "ticker": None,
        "exchange": None,
        "name": "Nexperia",
        "name_en": "Nexperia Holding B.V.",
        "country": "Netherlands",
        "industry": None,
        "description": None,
        "website": "https://www.nexperia.com",
    },
    {
        "ticker": "ORCL",
        "exchange": "NYSE",
        "name": "Oracle",
        "name_en": "Oracle Corporation",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://www.oracle.com",
    },
    {
        "ticker": "6752",
        "exchange": "TSE",
        "name": "Panasonic",
        "name_en": "Panasonic Holdings Corporation",
        "country": "Japan",
        "industry": None,
        "description": None,
        "website": "https://holdings.panasonic/global/",
    },
    {
        "ticker": "4004",
        "exchange": "TSE",
        "name": "Resonac",
        "name_en": "Resonac Holdings Corporation",
        "country": "Japan",
        "industry": None,
        "description": None,
        "website": "https://www.resonac.com",
    },
    {
        "ticker": "009150",
        "exchange": "KRX",
        "name": "SEMCO",
        "name_en": "Samsung Electro-Mechanics Co., Ltd.",
        "country": "South Korea",
        "industry": None,
        "description": None,
        "website": "https://www.samsungsem.com",
    },
    {
        "ticker": "7911",
        "exchange": "TSE",
        "name": "Toppan",
        "name_en": "TOPPAN Holdings Inc.",
        "country": "Japan",
        "industry": None,
        "description": None,
        "website": "https://www.holdings.toppan.com",
    },
    {
        "ticker": "6139",
        "exchange": "TWSE",
        "name": "亞翔",
        "name_en": "L&K Engineering Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.lkeng.com.tw",
    },
    {
        "ticker": "6715",
        "exchange": "TWSE",
        "name": "嘉基科技",
        "name_en": "Lintes Technology Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.lintestech.com",
    },
    {
        "ticker": "8021",
        "exchange": "TWSE",
        "name": "尖點",
        "name_en": "Topoint Technology Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.topoint.tw",
    },
    {
        "ticker": "6706",
        "exchange": "TWSE",
        "name": "惠特",
        "name_en": "FitTech Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.fittech.com.tw",
    },
    {
        "ticker": "6531",
        "exchange": "TWSE",
        "name": "愛普",
        "name_en": "AP Memory Technology Corporation",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.apmemory.com",
    },
    {
        "ticker": "4749",
        "exchange": "TPEX",
        "name": "新應材",
        "name_en": "Advanced Echem Materials Company Limited",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.aemc.com.tw",
    },
    {
        "ticker": "2345",
        "exchange": "TWSE",
        "name": "智邦",
        "name_en": "Accton Technology Corporation",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.accton.com",
    },
    {
        "ticker": "002463",
        "exchange": "SZSE",
        "name": "滬電",
        "name_en": "WUS Printed Circuit (Kunshan) Co., Ltd.",
        "country": "China",
        "industry": None,
        "description": None,
        "website": "https://www.wuscn.com",
    },
    {
        "ticker": "3563",
        "exchange": "TWSE",
        "name": "牧德",
        "name_en": "MACHVISION Inc.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.machvision.com.tw",
    },
    {
        "ticker": "3665",
        "exchange": "TWSE",
        "name": "貿聯-KY",
        "name_en": "BizLink Holding Inc.",
        "country": "Cayman Islands",
        "industry": None,
        "description": None,
        "website": "https://www.bizlinktech.com",
    },
    {
        "ticker": "2317",
        "exchange": "TWSE",
        "name": "鴻海",
        "name_en": "Hon Hai Precision Industry Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.honhai.com",
    },
    {
        "ticker": "6088",
        "exchange": "HKEX",
        "name": "鴻騰精密",
        "name_en": "FIT Hon Teng Limited",
        "country": "Cayman Islands",
        "industry": None,
        "description": None,
        "website": "https://www.fit-foxconn.com",
    },
    {
        "ticker": "6953",
        "exchange": "TPEX",
        "name": "家碩",
        "name_en": "Gudeng Equipment Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.gdauto.com.tw",
    },
    {
        "ticker": "3081",
        "exchange": "TPEX",
        "name": "聯亞",
        "name_en": "LandMark Optoelectronics Corporation",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.lmoc.com.tw",
    },
    {
        "ticker": "4991",
        "exchange": "TPEX",
        "name": "環宇-KY",
        "name_en": "GCS Holdings, Inc.",
        "country": "Cayman Islands",
        "industry": None,
        "description": None,
        "website": "http://gcsincorp.com",
    },
    {
        "ticker": "6525",
        "exchange": "TWSE",
        "name": "捷敏-KY",
        "name_en": "GEM Services, Inc.",
        "country": "Cayman Islands",
        "industry": None,
        "description": None,
        "website": "https://www.gemservices.com",
    },
    {
        "ticker": "8358",
        "exchange": "TPEX",
        "name": "金居",
        "name_en": "Co-Tech Development Corp.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "http://www.co-tech.com",
    },
    {
        "ticker": "3485",
        "exchange": "TPEX",
        "name": "敘豐",
        "name_en": "Eclat Forever Machinery Co., Ltd.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.efm.com.tw",
    },
    {
        "ticker": "6826",
        "exchange": "TPEX_EMERGING",
        "name": "和淞",
        "name_en": "Taiwan Puritic Corp.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.jtpc.com.tw",
    },
    {
        "ticker": "2344",
        "exchange": "TWSE",
        "name": "華邦電",
        "name_en": "Winbond Electronics Corporation",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "https://www.winbond.com",
    },
    {
        "ticker": "7712",
        "exchange": "TPEX",
        "name": "博盛半導體",
        "name_en": "Potens Semiconductor Corp.",
        "country": "Taiwan",
        "industry": None,
        "description": None,
        "website": "http://www.potens-semi.com",
    },
    {
        "ticker": "GOOGL",
        "exchange": "NASDAQ",
        "name": "Google",
        "name_en": "Alphabet Inc.",
        "country": "United States",
        "industry": None,
        "description": None,
        "website": "https://abc.xyz",
    },
]


NODES = [
    {
        "name": "CSP Capex",
        "category": "demand",
        "description": "Cloud service provider capital spending on AI infrastructure.",
    },
    {
        "name": "AI Chip Demand",
        "category": "demand",
        "description": "Demand for GPUs, accelerators, and related AI compute chips.",
    },
    {
        "name": "Advanced Node",
        "category": "semiconductor",
        "description": "Leading-edge semiconductor manufacturing nodes used for AI chips.",
    },
    {
        "name": "CoWoS / Advanced Packaging",
        "category": "packaging",
        "description": "Advanced packaging capacity and technology for AI accelerators.",
    },
    {
        "name": "HBM",
        "category": "memory",
        "description": "High bandwidth memory used in AI accelerators.",
    },
    {
        "name": "ABF Substrate",
        "category": "substrate",
        "description": "High-end IC substrate used in advanced packages.",
    },
    {
        "name": "PCB / CCL",
        "category": "pcb",
        "description": "Printed circuit boards and copper-clad laminate for AI servers.",
    },
    {
        "name": "AI Server ODM",
        "category": "system",
        "description": "Original design manufacturers building AI servers.",
    },
    {
        "name": "Power / Cooling",
        "category": "infrastructure",
        "description": "Power supplies and thermal systems for AI servers and data centers.",
    },
    {
        "name": "PCB Wet Process Equipment",
        "category": "equipment",
        "description": "Wet process tools such as etching, brown oxide, and drying equipment used in PCB and substrate manufacturing.",
    },
    {
        "name": "Memory (DRAM / NAND / NOR)",
        "category": "memory",
        "description": "Server and general-purpose memory products outside the narrower HBM category, including DRAM, NAND, and NOR.",
    },
    {
        "name": "Passive Components / MLCC",
        "category": "components",
        "description": "Passive electronic components, including multilayer ceramic capacitors used in servers and power systems.",
    },
    {
        "name": "Semiconductor Packaging & Testing (OSAT)",
        "category": "packaging",
        "description": "Semiconductor assembly, packaging, and testing services beyond the narrower advanced-packaging category.",
    },
    {
        "name": "Semiconductor & Advanced Packaging Equipment",
        "category": "equipment",
        "description": "Manufacturing, inspection, and metrology equipment used in semiconductor and advanced-packaging processes.",
    },
    {
        "name": "Data Center Optical Interconnect",
        "category": "interconnect",
        "description": "Optical communication components and compound-semiconductor materials used for scale-out and scale-across data-center connectivity.",
    },
    {
        "name": "Power Semiconductors / Power IC",
        "category": "semiconductor",
        "description": "Power-management semiconductors such as MOSFETs and PMICs used upstream of server power systems.",
    },
    {
        "name": "Mature / Specialty Foundry",
        "category": "semiconductor",
        "description": "Mature-node and specialty semiconductor foundry capacity, including BCD and other non-leading-edge processes.",
    },
    {
        "name": "Semiconductor Facility Engineering / Cleanroom",
        "category": "infrastructure",
        "description": "Facility engineering, cleanroom, and utility-system integration services for semiconductor and related advanced-manufacturing sites.",
    },
]

EXPOSURES = [
    ("AMD", "AI Chip Demand", "exposed_to"),
    ("TSMC", "Advanced Node", "exposed_to"),
    ("TSMC", "CoWoS / Advanced Packaging", "exposed_to"),
    ("ASE", "CoWoS / Advanced Packaging", "exposed_to"),
    ("ASE", "Semiconductor Packaging & Testing (OSAT)", "exposed_to"),
    ("欣興", "ABF Substrate", "exposed_to"),
    ("欣興", "PCB / CCL", "exposed_to"),
    ("Gold Circuit", "PCB / CCL", "exposed_to"),
    ("Tripod", "PCB / CCL", "exposed_to"),
    ("Elite Material", "PCB / CCL", "exposed_to"),
    ("Wiwynn", "AI Server ODM", "exposed_to"),
    ("Quanta", "AI Server ODM", "exposed_to"),
    ("Delta", "Power / Cooling", "exposed_to"),
    ("奇鋐", "Power / Cooling", "exposed_to"),
    ("Qualcomm", "AI Chip Demand", "exposed_to"),
    ("揚博", "PCB Wet Process Equipment", "exposed_to"),
    ("勝宏", "PCB / CCL", "exposed_to"),
    ("景旺", "PCB / CCL", "exposed_to"),
    ("深南電路", "PCB / CCL", "exposed_to"),
    ("深南電路", "ABF Substrate", "exposed_to"),
    ("臻鼎-KY", "PCB / CCL", "exposed_to"),
    ("臻鼎-KY", "ABF Substrate", "exposed_to"),
    ("華通", "PCB / CCL", "exposed_to"),
    ("Ibiden", "ABF Substrate", "exposed_to"),
    ("南電", "ABF Substrate", "exposed_to"),
    ("景碩", "ABF Substrate", "exposed_to"),
    ("SK Hynix", "Memory (DRAM / NAND / NOR)", "exposed_to"),
    ("SK Hynix", "HBM", "exposed_to"),
    ("Samsung", "Memory (DRAM / NAND / NOR)", "exposed_to"),
    ("Samsung", "HBM", "exposed_to"),
    ("南亞科", "Memory (DRAM / NAND / NOR)", "exposed_to"),
    ("旺宏", "Memory (DRAM / NAND / NOR)", "exposed_to"),
    ("國巨", "Passive Components / MLCC", "exposed_to"),
    ("禾伸堂", "Passive Components / MLCC", "exposed_to"),
    ("力成", "Semiconductor Packaging & Testing (OSAT)", "exposed_to"),
    ("超豐", "Semiconductor Packaging & Testing (OSAT)", "exposed_to"),
    ("天虹", "Semiconductor & Advanced Packaging Equipment", "exposed_to"),
    ("志聖", "Semiconductor & Advanced Packaging Equipment", "exposed_to"),
    ("政美應用", "Semiconductor & Advanced Packaging Equipment", "exposed_to"),
    ("AXT", "Data Center Optical Interconnect", "exposed_to"),
    ("穩懋", "Data Center Optical Interconnect", "exposed_to"),
    ("富鼎", "Power Semiconductors / Power IC", "exposed_to"),
    ("聯電", "Mature / Specialty Foundry", "exposed_to"),
    # The document behind each of these is in docs/history/week-09-graph-evidence.md.
    ("Intel", "Advanced Node", "exposed_to"),
    ("Intel", "AI Chip Demand", "exposed_to"),
    ("Intel", "CoWoS / Advanced Packaging", "exposed_to"),
    ("ASML", "Semiconductor & Advanced Packaging Equipment", "exposed_to"),
    ("Micron", "Memory (DRAM / NAND / NOR)", "exposed_to"),
    ("Micron", "HBM", "exposed_to"),
    ("NVIDIA", "AI Chip Demand", "exposed_to"),
    ("漢唐", "Semiconductor Facility Engineering / Cleanroom", "exposed_to"),
    ("Broadcom", "AI Chip Demand", "exposed_to"),
    ("Lumentum", "Data Center Optical Interconnect", "exposed_to"),
    ("Meta", "CSP Capex", "exposed_to"),
    ("台半", "Power Semiconductors / Power IC", "exposed_to"),
    ("德微", "Power Semiconductors / Power IC", "exposed_to"),
    ("新盛力", "Power / Cooling", "exposed_to"),
    ("矽格", "Semiconductor Packaging & Testing (OSAT)", "exposed_to"),
    ("立隆電", "Passive Components / MLCC", "exposed_to"),
    ("鈦昇", "Semiconductor & Advanced Packaging Equipment", "exposed_to"),
    ("MediaTek", "AI Chip Demand", "exposed_to"),
    ("Microsoft", "CSP Capex", "exposed_to"),
    ("全新", "Data Center Optical Interconnect", "exposed_to"),
    ("力智", "Power Semiconductors / Power IC", "exposed_to"),
    ("家登", "Semiconductor & Advanced Packaging Equipment", "exposed_to"),
    ("金山電", "Passive Components / MLCC", "exposed_to"),
    ("鈺邦", "Passive Components / MLCC", "exposed_to"),
    ("Amazon", "CSP Capex", "exposed_to"),
    ("AT&S", "ABF Substrate", "exposed_to"),
    ("Coherent", "Data Center Optical Interconnect", "exposed_to"),
    ("Infineon", "Power Semiconductors / Power IC", "exposed_to"),
    ("Murata", "Passive Components / MLCC", "exposed_to"),
    ("Nexperia", "Power Semiconductors / Power IC", "exposed_to"),
    ("Panasonic", "Passive Components / MLCC", "exposed_to"),
    ("SEMCO", "Passive Components / MLCC", "exposed_to"),
    ("Toppan", "ABF Substrate", "exposed_to"),
    ("亞翔", "Semiconductor Facility Engineering / Cleanroom", "exposed_to"),
    ("嘉基科技", "Data Center Optical Interconnect", "exposed_to"),
    ("愛普", "Passive Components / MLCC", "exposed_to"),
    ("滬電", "PCB / CCL", "exposed_to"),
    ("貿聯-KY", "Power / Cooling", "exposed_to"),
    ("貿聯-KY", "Data Center Optical Interconnect", "exposed_to"),
    ("鴻海", "AI Server ODM", "exposed_to"),
    ("鴻騰精密", "Data Center Optical Interconnect", "exposed_to"),
    ("家碩", "Semiconductor & Advanced Packaging Equipment", "exposed_to"),
    ("聯亞", "Data Center Optical Interconnect", "exposed_to"),
    ("環宇-KY", "Data Center Optical Interconnect", "exposed_to"),
    ("捷敏-KY", "Semiconductor Packaging & Testing (OSAT)", "exposed_to"),
    ("金居", "PCB / CCL", "exposed_to"),
    ("敘豐", "PCB Wet Process Equipment", "exposed_to"),
    ("和淞", "Semiconductor Facility Engineering / Cleanroom", "exposed_to"),
    ("華邦電", "Memory (DRAM / NAND / NOR)", "exposed_to"),
    ("博盛半導體", "Power Semiconductors / Power IC", "exposed_to"),
    ("Google", "CSP Capex", "exposed_to"),
    ("Oracle", "CSP Capex", "exposed_to"),
    ("營邦", "AI Server ODM", "exposed_to"),
]

# From, to, type. The type says which end is the supplier, not the arrow:
# supplier_to and upstream_of mean that `from` supplies `to`, depends_on and
# customer_of that `to` supplies `from`, and related_to that neither does.
# The source of each is in docs/history/week-09-graph-evidence.md.
RELATIONS = [
    # What cloud companies buy.
    ("CSP Capex", "AI Server ODM", "customer_of"),
    ("CSP Capex", "AI Chip Demand", "customer_of"),
    ("CSP Capex", "Data Center Optical Interconnect", "customer_of"),
    ("CSP Capex", "Memory (DRAM / NAND / NOR)", "customer_of"),
    # What goes into a server.
    ("AI Server ODM", "AI Chip Demand", "depends_on"),
    ("PCB / CCL", "AI Server ODM", "supplier_to"),
    ("Power / Cooling", "AI Server ODM", "supplier_to"),
    ("Memory (DRAM / NAND / NOR)", "AI Server ODM", "supplier_to"),
    ("Passive Components / MLCC", "AI Server ODM", "supplier_to"),
    ("Power Semiconductors / Power IC", "AI Server ODM", "supplier_to"),
    # What goes into a server's power system.
    ("Passive Components / MLCC", "Power / Cooling", "supplier_to"),
    ("Power Semiconductors / Power IC", "Power / Cooling", "supplier_to"),
    # What an AI chip needs.
    ("AI Chip Demand", "Advanced Node", "depends_on"),
    ("AI Chip Demand", "HBM", "depends_on"),
    ("AI Chip Demand", "CoWoS / Advanced Packaging", "depends_on"),
    ("AI Chip Demand", "Semiconductor Packaging & Testing (OSAT)", "depends_on"),
    # What advanced packaging needs.
    ("Advanced Node", "CoWoS / Advanced Packaging", "upstream_of"),
    ("HBM", "CoWoS / Advanced Packaging", "supplier_to"),
    ("CoWoS / Advanced Packaging", "ABF Substrate", "depends_on"),
    (
        "Semiconductor Packaging & Testing (OSAT)",
        "CoWoS / Advanced Packaging",
        "related_to",
    ),
    # Around the packaging and test companies.
    ("ABF Substrate", "Semiconductor Packaging & Testing (OSAT)", "supplier_to"),
    (
        "Mature / Specialty Foundry",
        "Semiconductor Packaging & Testing (OSAT)",
        "upstream_of",
    ),
    (
        "Semiconductor Packaging & Testing (OSAT)",
        "Memory (DRAM / NAND / NOR)",
        "supplier_to",
    ),
    (
        "Semiconductor Packaging & Testing (OSAT)",
        "Power Semiconductors / Power IC",
        "supplier_to",
    ),
    # What foundries make, and the memory that HBM competes with.
    ("Mature / Specialty Foundry", "Power Semiconductors / Power IC", "supplier_to"),
    ("Mature / Specialty Foundry", "Data Center Optical Interconnect", "supplier_to"),
    ("HBM", "Memory (DRAM / NAND / NOR)", "related_to"),
    # Who buys equipment.
    ("Semiconductor & Advanced Packaging Equipment", "Advanced Node", "supplier_to"),
    (
        "Semiconductor & Advanced Packaging Equipment",
        "CoWoS / Advanced Packaging",
        "supplier_to",
    ),
    (
        "Semiconductor & Advanced Packaging Equipment",
        "Memory (DRAM / NAND / NOR)",
        "supplier_to",
    ),
    ("Semiconductor & Advanced Packaging Equipment", "HBM", "supplier_to"),
    (
        "Semiconductor & Advanced Packaging Equipment",
        "Semiconductor Packaging & Testing (OSAT)",
        "supplier_to",
    ),
    (
        "Semiconductor & Advanced Packaging Equipment",
        "Mature / Specialty Foundry",
        "supplier_to",
    ),
    (
        "Semiconductor & Advanced Packaging Equipment",
        "Data Center Optical Interconnect",
        "supplier_to",
    ),
    (
        "Semiconductor & Advanced Packaging Equipment",
        "Power Semiconductors / Power IC",
        "supplier_to",
    ),
    ("PCB Wet Process Equipment", "PCB / CCL", "upstream_of"),
    ("PCB Wet Process Equipment", "ABF Substrate", "upstream_of"),
    # Whose plants facility engineering builds. No signal is ever on that node (its name is
    # not in the extraction prompt), so these four show on the pages and find no evidence.
    ("Semiconductor Facility Engineering / Cleanroom", "Advanced Node", "supplier_to"),
    (
        "Semiconductor Facility Engineering / Cleanroom",
        "CoWoS / Advanced Packaging",
        "supplier_to",
    ),
    (
        "Semiconductor Facility Engineering / Cleanroom",
        "Memory (DRAM / NAND / NOR)",
        "supplier_to",
    ),
    (
        "Semiconductor Facility Engineering / Cleanroom",
        "Mature / Specialty Foundry",
        "supplier_to",
    ),
]


def validate_graph_seed() -> None:
    company_names = [company["name"] for company in COMPANIES]
    listed_company_keys = []
    for company in COMPANIES:
        exchange = company["exchange"]
        ticker = company["ticker"]
        if (exchange is None) != (ticker is None):
            raise ValueError(
                f"Company {company['name']} must provide both exchange and ticker "
                "or leave both null."
            )
        if exchange is not None:
            listed_company_keys.append((exchange, ticker))
    node_names = [node["name"] for node in NODES]
    exposure_keys = [
        (company_name, node_name) for company_name, node_name, _ in EXPOSURES
    ]
    relation_keys = [
        (from_node_name, to_node_name) for from_node_name, to_node_name, _ in RELATIONS
    ]

    if len(company_names) != len(set(company_names)):
        raise ValueError("COMPANIES contains duplicate names.")
    if len(listed_company_keys) != len(set(listed_company_keys)):
        raise ValueError("COMPANIES contains duplicate exchange/ticker pairs.")
    if len(node_names) != len(set(node_names)):
        raise ValueError("NODES contains duplicate names.")
    if len(exposure_keys) != len(set(exposure_keys)):
        raise ValueError("EXPOSURES contains duplicate company/node pairs.")
    if len(relation_keys) != len(set(relation_keys)):
        raise ValueError("RELATIONS contains duplicate node pairs.")

    for company_name, node_name, exposure_type in EXPOSURES:
        if company_name not in company_names:
            raise ValueError(f"Unknown exposure company: {company_name}")
        if node_name not in node_names:
            raise ValueError(f"Unknown exposure node: {node_name}")
        RelationType(exposure_type)

    for from_node_name, to_node_name, relation_type in RELATIONS:
        if from_node_name not in node_names:
            raise ValueError(f"Unknown relation node: {from_node_name}")
        if to_node_name not in node_names:
            raise ValueError(f"Unknown relation node: {to_node_name}")
        RelationType(relation_type)


def get_or_create_company(db, company_data: dict) -> Company:
    company = db.scalar(select(Company).where(Company.name == company_data["name"]))

    if company is not None:
        return company

    company = Company(**company_data)
    db.add(company)
    db.flush()
    return company


def get_or_create_node(db, node_data: dict) -> SupplyChainNode:
    node = db.scalar(
        select(SupplyChainNode).where(SupplyChainNode.name == node_data["name"])
    )

    if node is not None:
        return node

    node = SupplyChainNode(**node_data)
    db.add(node)
    db.flush()
    return node


def create_exposure(
    db,
    company: Company,
    node: SupplyChainNode,
    exposure_type: str,
) -> None:
    existing = db.scalar(
        select(CompanyNodeExposure).where(
            CompanyNodeExposure.company_id == company.id,
            CompanyNodeExposure.node_id == node.id,
        )
    )

    if existing is not None:
        existing.exposure_type = exposure_type
        existing.description = f"{company.name} is exposed to {node.name}."
        existing.confidence_level = "medium"
        return

    exposure = CompanyNodeExposure(
        company_id=company.id,
        node_id=node.id,
        exposure_type=exposure_type,
        description=f"{company.name} is exposed to {node.name}.",
        confidence_level="medium",
        evidence_text=None,
    )
    db.add(exposure)


def create_relation(
    db,
    from_node: SupplyChainNode,
    to_node: SupplyChainNode,
    relation_type: str,
) -> None:
    existing = db.scalar(
        select(SupplyChainNodeRelation).where(
            SupplyChainNodeRelation.from_node_id == from_node.id,
            SupplyChainNodeRelation.to_node_id == to_node.id,
        )
    )

    if existing is not None:
        existing.relation_type = relation_type
        existing.description = f"{from_node.name} {relation_type} {to_node.name}."
        existing.confidence_level = "medium"
        return

    relation = SupplyChainNodeRelation(
        from_node_id=from_node.id,
        to_node_id=to_node.id,
        relation_type=relation_type,
        description=f"{from_node.name} {relation_type} {to_node.name}.",
        confidence_level="medium",
        evidence_text=None,
    )
    db.add(relation)


def seed_supply_chain_graph(db: Session) -> None:
    validate_graph_seed()
    companies = {}
    nodes = {}
    for company_data in COMPANIES:
        company = get_or_create_company(db, company_data)
        companies[company.name] = company

    for node_data in NODES:
        node = get_or_create_node(db, node_data)
        nodes[node.name] = node

    for company_name, node_name, exposure_type in EXPOSURES:
        create_exposure(
            db=db,
            company=companies[company_name],
            node=nodes[node_name],
            exposure_type=exposure_type,
        )

    for from_node_name, to_node_name, relation_type in RELATIONS:
        create_relation(
            db=db,
            from_node=nodes[from_node_name],
            to_node=nodes[to_node_name],
            relation_type=relation_type,
        )

    db.flush()


def _print_seed_result() -> None:
    print(f"Canonical graph ready with {len(COMPANIES)} companies.")
    print(f"Canonical graph ready with {len(NODES)} supply-chain nodes.")
    print(f"Canonical graph ready with {len(EXPOSURES)} company-node exposures.")
    print(f"Canonical graph ready with {len(RELATIONS)} supply-chain node relations.")


def main() -> None:
    db = SessionLocal()
    try:
        seed_supply_chain_graph(db)
        db.commit()
        _print_seed_result()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
