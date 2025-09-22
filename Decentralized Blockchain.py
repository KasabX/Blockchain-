from hashlib import sha256
import json, time, requests
from flask import Flask, request

class Header:
    def __init__(self, version, previous_hash, merkle_root, timestamp, difficulty, nonce=0):
        self.version = version
        self.previous_hash = previous_hash
        self.merkle_root = merkle_root
        self.timestamp = timestamp
        self.difficulty = difficulty
        self.nonce = nonce
    def json(self):
        return json.dumps(self.__dict__, sort_keys=True)

class Block:
    def __init__(self, index, header, transactions_count, transactions):
        self.index = index
        self.header = header
        self.transactions_count = transactions_count
        self.transactions = transactions
        self.hash = self.compute_hash()
    def compute_hash(self):
        return sha256(self.header.json().encode()).hexdigest()

class Blockchain:
    def __init__(self):
        self.unconfirmed_transactions = []
        self.chain = []
        self.peers = set()
        self.create_genesis_block()

    @property
    def last_block(self):
        return self.chain[-1]

    def merkle(self, txs):
        if not txs: return sha256(b'').hexdigest()
        h = sha256()
        for t in txs: h.update(str(t).encode())
        return h.hexdigest()

    def add_block(self, block, proof):
        prev_hash = '0' if len(self.chain) == 0 else self.last_block.hash
        if prev_hash != block.header.previous_hash: return False
        if not self.is_valid_proof(block, proof): return False
        block.hash = proof
        self.chain.append(block)
        return True

    def is_valid_proof(self, block, block_hash):
        return block_hash == block.compute_hash() and block_hash.startswith('0' * block.header.difficulty)

    def proof_of_work(self, block):
        target = '0' * block.header.difficulty
        block.header.nonce = 0
        h = block.compute_hash()
        while not h.startswith(target):
            block.header.nonce += 1
            h = block.compute_hash()
        return h

    def add_new_transaction(self, tx):
        self.unconfirmed_transactions.append(tx)

    def mine(self):
        if not self.unconfirmed_transactions: return False
        if len(self.chain) == 0:
            hdr = Header(1, "0", self.merkle(self.unconfirmed_transactions), time.time(), 2, 0)
            blk = Block(0, hdr, len(self.unconfirmed_transactions), self.unconfirmed_transactions)
        else:
            last = self.last_block
            hdr = Header(1, last.hash, self.merkle(self.unconfirmed_transactions), time.time(), 2, 0)
            blk = Block(last.index + 1, hdr, len(self.unconfirmed_transactions), self.unconfirmed_transactions)
        proof = self.proof_of_work(blk)
        ok = self.add_block(blk, proof)
        self.unconfirmed_transactions = []
        return blk.index if ok else False

    def create_genesis_block(self):
        self.add_new_transaction("Basecoin->Raed->50")
        self.mine()

    def register_peer(self, url):
        if not url: return
        if not url.startswith("http"): url = "http://" + url
        self.peers.add(url.rstrip("/"))

    def valid_chain(self, chain_dicts):
        def to_block(d):
            hdr_dict = json.loads(d["header"]) if isinstance(d["header"], str) else d["header"]
            h = Header(hdr_dict["version"], hdr_dict["previous_hash"], hdr_dict["merkle_root"], hdr_dict["timestamp"], hdr_dict["difficulty"], hdr_dict.get("nonce",0))
            b = Block(d["index"], h, d["transactions_count"], d["transactions"])
            b.hash = d["hash"]
            return b
        if not chain_dicts: return False
        blocks = [to_block(x) for x in chain_dicts]
        for i, b in enumerate(blocks):
            if b.compute_hash() != b.hash: return False
            if not b.hash.startswith('0' * b.header.difficulty): return False
            if i == 0:
                if b.header.previous_hash != "0": return False
            else:
                if b.header.previous_hash != blocks[i-1].hash: return False
        return True

    def replace_chain(self, new_chain_dicts):
        if not self.valid_chain(new_chain_dicts): return False
        self.chain = []
        for d in new_chain_dicts:
            hdr_dict = json.loads(d["header"]) if isinstance(d["header"], str) else d["header"]
            h = Header(hdr_dict["version"], hdr_dict["previous_hash"], hdr_dict["merkle_root"], hdr_dict["timestamp"], hdr_dict["difficulty"], hdr_dict.get("nonce",0))
            b = Block(d["index"], h, d["transactions_count"], d["transactions"])
            b.hash = d["hash"]
            self.chain.append(b)
        return True

    def consensus(self):
        longest = None
        max_len = len(self.chain)
        for p in list(self.peers):
            try:
                r = requests.get(p + "/chain", timeout=5)
                if r.status_code != 200: continue
                data = r.json()
                length = data.get("length", 0)
                chain = data.get("chain", [])
                if length > max_len and self.valid_chain(chain):
                    max_len = length
                    longest = chain
            except: pass
        if longest:
            return self.replace_chain(longest)
        return False

app = Flask(__name__)
blockchain = Blockchain()

@app.route('/chain', methods=['GET'])
def get_chain():
    chain_data = []
    for block in blockchain.chain:
        nblock = {'index': block.index,
                  'header': block.header.json(),
                  'transactions_count': block.transactions_count,
                  'transactions': block.transactions,
                  'hash': block.hash}
        chain_data.append(nblock)
    return json.dumps({"length": len(chain_data), "chain": chain_data})

@app.route('/tx/new', methods=['POST'])
def new_tx():
    data = request.get_json(silent=True) or {}
    tx = data.get("tx")
    if not tx: return json.dumps({"error":"missing tx"}), 400
    blockchain.add_new_transaction(tx)
    return json.dumps({"ok": True})

@app.route('/mine', methods=['GET'])
def mine():
    idx = blockchain.mine()
    if idx is False: return json.dumps({"mined": False, "reason": "no tx"}), 200
    return json.dumps({"mined": True, "index": idx})

@app.route('/nodes/register', methods=['POST'])
def register_nodes():
    data = request.get_json(silent=True) or {}
    nodes = data.get("nodes", [])
    for n in nodes: blockchain.register_peer(n)
    return json.dumps({"peers": list(blockchain.peers)})

@app.route('/consensus', methods=['GET'])
def consensus():
    changed = blockchain.consensus()
    return json.dumps({"replaced": bool(changed), "length": len(blockchain.chain)})

if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", "5000"))
    app.run(debug=False, port=port)
