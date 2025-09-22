import hashlib, json, time

class Block:
    def __init__(self, index, timestamp, data, previous_hash, nonce=0):
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.nonce = nonce
        self.hash = self.compute_hash()

    def compute_hash(self):
        block_string = json.dumps(self.__dict__, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

class Blockchain:
    def __init__(self, difficulty=2):
        self.chain = []
        self.difficulty = difficulty
        self.create_genesis_block()

    def create_genesis_block(self):
        genesis = Block(0, time.time(), "Genesis Block", "0")
        self.chain.append(genesis)

    # 1. setBlock → add new block
    def setBlock(self, data):
        prev = self.chain[-1]
        new_block = Block(len(self.chain), time.time(), data, prev.hash)
        mined_hash = self.mineBlock(new_block)
        new_block.hash = mined_hash
        self.chain.append(new_block)

    # 2. getBlock → retrieve block by index
    def getBlock(self, index):
        if 0 <= index < len(self.chain):
            return self.chain[index].__dict__
        return None

    # 3. blocksExplorer → print whole chain
    def blocksExplorer(self):
        for block in self.chain:
            print(vars(block))

    # 4. mineBlock → proof-of-work
    def mineBlock(self, block):
        prefix = "0" * self.difficulty
        while not block.hash.startswith(prefix):
            block.nonce += 1
            block.hash = block.compute_hash()
        return block.hash

# -------- demo ----------
if __name__ == "__main__":
    bc = Blockchain()

    bc.setBlock("Alice -> Bob : 5")
    bc.setBlock("Bob -> Charlie : 2")

    print("Block at index 1:", bc.getBlock(1))
    print("\nExplorer:")
    bc.blocksExplorer()
