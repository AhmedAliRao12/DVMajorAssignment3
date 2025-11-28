import pandas as pd
import networkx as nx
import json
from collections import defaultdict
import re


def extract_country(affiliation_str):
    """
    Extract countries from affiliation string.
    Country is typically the last part after the last comma in each affiliation.
    """
    if pd.isna(affiliation_str):
        return []

    # Split by semicolon to get individual author affiliations
    affiliations = affiliation_str.split(';')
    countries = []

    for aff in affiliations:
        # Country is typically after the last comma
        parts = aff.split(',')
        if len(parts) > 0:
            country = parts[-1].strip()
            # Remove postal codes and other numeric data
            country = re.sub(r'\d+', '', country).strip()
            if country:
                countries.append(country)

    return countries


def parse_authors_with_affiliations(authors_str, affiliations_str):
    """
    Parse authors and match them with their countries from affiliations.
    Returns a list of dictionaries with 'name' and 'country' keys.
    """
    if pd.isna(authors_str) or pd.isna(affiliations_str):
        return []

    # Parse author names
    authors = [a.strip() for a in authors_str.split(',')]

    # Extract countries
    countries = extract_country(affiliations_str)

    # Match authors with countries (assuming order correspondence)
    author_country_pairs = []
    for i, author in enumerate(authors):
        # Use corresponding country if available, otherwise use first country or 'Unknown'
        if i < len(countries):
            country = countries[i]
        elif countries:
            country = countries[0]
        else:
            country = 'Unknown'

        author_country_pairs.append({
            'name': author,
            'country': country
        })

    return author_country_pairs


def build_author_network(csv_file_path):
    """
    Build author collaboration network from CSV file.
    Returns NetworkX graph and author information dictionary.
    """
    # Load CSV data
    print(f"Loading data from {csv_file_path}...")
    df = pd.read_csv(csv_file_path)

    # Filter out records missing essential fields
    initial_count = len(df)
    df = df.dropna(subset=['Authors', 'Authors with affiliations', 'Title'])
    filtered_count = len(df)
    print(f"Filtered {initial_count - filtered_count} records missing essential fields")
    print(f"Processing {filtered_count} publications...")

    # Initialize graph and author info storage
    G = nx.Graph()
    author_info = {}

    # Process each publication
    for idx, row in df.iterrows():
        authors_data = parse_authors_with_affiliations(
            row['Authors'],
            row['Authors with affiliations']
        )

        # Add nodes for each author
        for author_data in authors_data:
            author_name = author_data['name']
            country = author_data['country']

            # Initialize author info if first encounter
            if author_name not in author_info:
                author_info[author_name] = {
                    'country': country,
                    'affiliation': row['Authors with affiliations'],
                    'papers': []
                }

            # Add paper to author's publication list
            author_info[author_name]['papers'].append(row['Title'])

        # Create edges between co-authors (collaboration links)
        for i in range(len(authors_data)):
            for j in range(i + 1, len(authors_data)):
                author1 = authors_data[i]['name']
                author2 = authors_data[j]['name']

                # Add or update edge weight
                if G.has_edge(author1, author2):
                    G[author1][author2]['weight'] += 1
                else:
                    G.add_edge(author1, author2, weight=1)

    return G, author_info


def identify_top_countries(author_info, top_n=10):
    """
    Identify top N countries by number of authors.
    Returns list of country names and detailed statistics.
    """
    country_counts = defaultdict(int)

    for author, info in author_info.items():
        country_counts[info['country']] += 1

    # Sort and get top N countries
    top_countries = sorted(
        country_counts.items(),
        key=lambda x: x[1],
        reverse=True
    )[:top_n]

    top_country_names = [c[0] for c in top_countries]

    return top_country_names, top_countries


def create_network_json(G, author_info, output_file='network.json', top_n_countries=10):
    """
    Create JSON file with network data including nodes, links, and statistics.
    """
    print("\nBuilding network JSON structure...")

    # Identify top countries
    top_country_names, top_countries = identify_top_countries(author_info, top_n_countries)

    # Build nodes list
    nodes = []
    for author in G.nodes():
        country = author_info[author]['country']
        nodes.append({
            'id': author,
            'country': country,
            'affiliation': author_info[author]['affiliation'],
            'papers': author_info[author]['papers'],
            'degree': G.degree(author),
            'isTopCountry': country in top_country_names
        })

    # Build links list
    links = []
    for edge in G.edges(data=True):
        links.append({
            'source': edge[0],
            'target': edge[1],
            'weight': edge[2]['weight']
        })

    # Create complete network data structure
    network_data = {
        'nodes': nodes,
        'links': links,
        # 'metadata': {
        #     'total_authors': len(nodes),
        #     'total_collaborations': len(links),
        #     'top_countries': [
        #         {'country': c[0], 'author_count': c[1]}
        #         for c in top_countries
        #     ]
        # }
    }

    # Save to JSON file
    print(f"Saving network to {output_file}...")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(network_data, f, indent=2, ensure_ascii=False)

    # Print summary statistics
    print("\n" + "=" * 60)
    print("NETWORK STATISTICS")
    print("=" * 60)
    print(f"Total authors: {len(nodes)}")
    print(f"Total collaboration links: {len(links)}")
    print(f"\nTop {len(top_countries)} countries by author count:")
    for i, (country, count) in enumerate(top_countries, 1):
        print(f"  {i}. {country}: {count} authors")
    print("=" * 60)

    return network_data


def main():
    """
    Main function to execute the CSV to JSON network transformation.
    """
    # Configuration
    INPUT_CSV = 'data_scopus.csv'  # Change this to your CSV file path
    OUTPUT_JSON = 'data.json'
    TOP_N_COUNTRIES = 10

    try:
        # Build network from CSV
        G, author_info = build_author_network(INPUT_CSV)

        # Create and save JSON
        network_data = create_network_json(
            G,
            author_info,
            OUTPUT_JSON,
            TOP_N_COUNTRIES
        )

        print(f"\n✓ Successfully created {OUTPUT_JSON}")

    except FileNotFoundError:
        print(f"Error: Could not find file '{INPUT_CSV}'")
        print("Please ensure the CSV file exists in the current directory.")
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()