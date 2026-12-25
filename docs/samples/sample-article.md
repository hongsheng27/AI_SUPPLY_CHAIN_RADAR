This article is an illustration written for this repository. It is general background, not news.

# Three parts that have to arrive together

An AI accelerator is not one chip. It is a logic die, several stacks of memory and a substrate that carries them, joined in one package. It can only ship when all of them are ready, so the slowest part sets the pace for the rest.

## Advanced packaging

Ordinary packaging puts one die in one housing. Advanced packaging places the logic die and its memory side by side on a thin interposer, close enough to exchange data over thousands of very short wires. TSMC offers this as CoWoS, and NVIDIA's data-center GPUs are a well-known example of chips built this way. ASE is the best-known of the companies that package and test chips for others.

Packaging capacity is slow to expand. It needs its own clean rooms, bonding tools and inspection equipment, and the makers of those tools have waiting lists of their own. When orders for accelerators rise, packaging capacity therefore tends to run short before wafer capacity does.

## High-bandwidth memory

HBM is DRAM that is stacked vertically and wired through the silicon. It sits beside the logic die and feeds it much faster than ordinary memory can. SK hynix, Samsung and Micron make it.

HBM takes more wafer area for each bit than standard DRAM, and every added layer is one more chance of a defect. So when memory makers move production lines to HBM, the supply of ordinary DRAM tightens as well. Each customer also has to qualify a new HBM generation before it can ship in volume, so a shortage at one buyer cannot simply be filled with parts made for another.

## ABF substrates

Under the interposer sits the substrate, a small and very dense circuit board that connects the package to the server board. Its insulating layers are made of build-up film, the material Ajinomoto is known for. Ibiden and Unimicron are among the companies that turn the film into finished substrates.

Accelerators ask a lot of substrates. Each new generation uses a larger package with more layers, and a larger, thicker substrate is more likely to warp or fail inspection. Fewer good units come off the same line, so demand for substrate capacity can grow faster than the number of accelerators sold.

## How the three pull on each other

More packaging capacity helps little when there is not enough HBM to place on the interposer, and plenty of HBM is no use while the substrates are late. Relief in one place therefore tends to move the shortage to the next place instead of ending it.

This suggests a simple habit for anyone who follows the supply chain: ask which of the three is short today, and which would be short next if that one were solved. The signs to look for are longer lead times for substrates, memory makers saying that their HBM output is already committed, and new orders for bonding and inspection tools.
